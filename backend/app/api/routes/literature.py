from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.agents.literature_agent import literature_agent
from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import ResearchPaper, User
from app.schemas.schemas import LiteratureSearchRequest, PaperOut
from app.services.research_apis import sort_papers_by_publication_date

router = APIRouter(prefix="/api/literature", tags=["Literature Discovery"])


@router.post("/search")
async def search_literature(
    payload: LiteratureSearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    project = get_owned_project(db, payload.project_id, current_user.id)
    result = await literature_agent.discover_papers(
        query=payload.query,
        keywords=payload.keywords or project.keywords,
        sources=payload.sources,
        max_results=payload.max_results,
    )

    papers = result.get("papers", [])
    errors = result.get("errors", {})

    if not papers and errors:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"External academic APIs failed: {errors}",
        )

    saved_records: List[PaperOut] = []
    for p in papers:
        existing = (
            db.query(ResearchPaper)
            .filter(
                ResearchPaper.project_id == project.id,
                ResearchPaper.user_id == current_user.id,
                ResearchPaper.title == p["title"][:600],
            )
            .first()
        )
        if existing:
            updated = False
            if not existing.publication_date and p.get("publication_date"):
                existing.publication_date = p.get("publication_date")
                updated = True
            if not existing.publication_year and p.get("publication_year"):
                existing.publication_year = p.get("publication_year")
                updated = True
            if updated:
                db.commit()
                db.refresh(existing)
            saved_records.append(PaperOut.model_validate(existing))
            continue

        record = ResearchPaper(
            project_id=project.id,
            user_id=current_user.id,
            title=p["title"][:600],
            authors=p.get("authors", []),
            abstract=p.get("abstract", ""),
            publication_year=p.get("publication_year"),
            publication_date=p.get("publication_date"),
            doi=p.get("doi"),
            arxiv_id=p.get("arxiv_id"),
            semantic_scholar_id=p.get("semantic_scholar_id"),
            url=p.get("url"),
            source=p.get("source", "arxiv"),
            relevance_score=p.get("relevance_score", 0.0),
            citation_count=p.get("citation_count"),
            is_saved=False,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        saved_records.append(PaperOut.model_validate(record))

    return {
        "papers": saved_records,
        "errors": errors,
        "queries_executed": result.get("queries_executed", []),
    }


@router.get("/{project_id}", response_model=List[PaperOut])
def get_project_papers(
    project_id: int,
    saved_only: bool = False,
    sort_by: str = Query("newest", pattern="^(newest|oldest|relevance)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    query = db.query(ResearchPaper).filter(
        ResearchPaper.project_id == project_id,
        ResearchPaper.user_id == current_user.id,
    )
    if saved_only:
        query = query.filter(ResearchPaper.is_saved.is_(True))
    papers = query.order_by(ResearchPaper.relevance_score.desc(), ResearchPaper.id.desc()).all()
    if sort_by in ("newest", "oldest"):
        return sort_papers_by_publication_date(papers, order=sort_by)
    return papers


@router.patch("/{paper_id}/save", response_model=PaperOut)
def toggle_save_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    paper = (
        db.query(ResearchPaper)
        .filter(ResearchPaper.id == paper_id, ResearchPaper.user_id == current_user.id)
        .first()
    )
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    paper.is_saved = not paper.is_saved
    db.commit()
    db.refresh(paper)
    return paper


@router.delete("/{paper_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_paper(
    paper_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    paper = (
        db.query(ResearchPaper)
        .filter(ResearchPaper.id == paper_id, ResearchPaper.user_id == current_user.id)
        .first()
    )
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    db.delete(paper)
    db.commit()
    return None
