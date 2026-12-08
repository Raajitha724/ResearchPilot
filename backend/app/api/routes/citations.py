from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.citation_agent import citation_agent
from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import Citation, GeneratedReport, ResearchPaper, User
from app.schemas.schemas import CitationGenerateRequest, CitationOut

router = APIRouter(prefix="/api/citations", tags=["Citations"])


@router.post("/generate")
async def generate_citations(
    payload: CitationGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    project = get_owned_project(db, payload.project_id, current_user.id)

    papers_query = db.query(ResearchPaper).filter(
        ResearchPaper.project_id == project.id,
        ResearchPaper.user_id == current_user.id,
    )
    if payload.paper_ids:
        papers_query = papers_query.filter(ResearchPaper.id.in_(payload.paper_ids))
    papers = papers_query.all()

    if not papers:
        raise HTTPException(
            status_code=400,
            detail="No papers found for this project. Discover or upload papers first.",
        )

    report_text = None
    if payload.report_id:
        report = (
            db.query(GeneratedReport)
            .filter(
                GeneratedReport.id == payload.report_id,
                GeneratedReport.user_id == current_user.id,
            )
            .first()
        )
        if report:
            report_text = str(report.sections_json)

    papers_dicts = [
        {
            "id": p.id,
            "title": p.title,
            "authors": p.authors,
            "publication_year": p.publication_year,
            "doi": p.doi,
            "arxiv_id": p.arxiv_id,
            "url": p.url,
            "source": p.source,
        }
        for p in papers
    ]

    result = await citation_agent.generate_and_verify(papers_dicts, report_text=report_text)

    saved: List[CitationOut] = []
    for c in result["citations"]:
        existing = (
            db.query(Citation)
            .filter(
                Citation.project_id == project.id,
                Citation.user_id == current_user.id,
                Citation.paper_id == c.get("paper_id"),
            )
            .first()
        )
        if existing:
            existing.ieee_text = c["ieee_text"]
            existing.apa_text = c["apa_text"]
            existing.mla_text = c["mla_text"]
            existing.bibtex_text = c["bibtex_text"]
            existing.missing_fields = c["missing_fields"]
            existing.source_url = c.get("source_url")
            db.commit()
            db.refresh(existing)
            saved.append(CitationOut.model_validate(existing))
        else:
            rec = Citation(
                project_id=project.id,
                user_id=current_user.id,
                paper_id=c.get("paper_id"),
                paper_title=c["paper_title"][:600],
                ieee_text=c["ieee_text"],
                apa_text=c["apa_text"],
                mla_text=c["mla_text"],
                bibtex_text=c["bibtex_text"],
                missing_fields=c["missing_fields"],
                source_url=c.get("source_url"),
                is_consistent=True,
            )
            db.add(rec)
            db.commit()
            db.refresh(rec)
            saved.append(CitationOut.model_validate(rec))

    return {
        "citations": saved,
        "consistency_notes": result["consistency_notes"],
    }


@router.get("/{project_id}", response_model=List[CitationOut])
def list_citations(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    return (
        db.query(Citation)
        .filter(
            Citation.project_id == project_id,
            Citation.user_id == current_user.id,
        )
        .order_by(Citation.id.desc())
        .all()
    )
