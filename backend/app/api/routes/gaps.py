from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.research_gap_agent import research_gap_agent
from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import PaperSummary, ResearchGap, User
from app.schemas.schemas import GapAnalyzeRequest, ResearchGapOut
from app.services.groq_service import GroqAPIError, GroqConfigError

router = APIRouter(prefix="/api/gaps", tags=["Research Gaps"])


@router.post("/analyze", response_model=List[ResearchGapOut])
async def analyze_gaps(
    payload: GapAnalyzeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, payload.project_id, current_user.id)
    query = db.query(PaperSummary).filter(
        PaperSummary.project_id == project.id,
        PaperSummary.user_id == current_user.id,
    )
    if payload.summary_ids:
        query = query.filter(PaperSummary.id.in_(payload.summary_ids))
    summaries = query.order_by(PaperSummary.created_at.desc()).all()

    if not summaries:
        raise HTTPException(
            status_code=400,
            detail="No paper summaries found for this project. Summarize at least one paper first.",
        )

    summaries_dicts = [
        {
            "title": s.title,
            "research_objective": s.research_objective,
            "methodology": s.methodology,
            "dataset": s.dataset,
            "results": s.results,
            "limitations": s.limitations,
        }
        for s in summaries
    ]

    try:
        gaps_data = await research_gap_agent.identify_gaps(
            topic=project.topic,
            summaries=summaries_dicts,
        )
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except (GroqAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    created: List[ResearchGap] = []
    for g in gaps_data:
        record = ResearchGap(
            project_id=project.id,
            user_id=current_user.id,
            gap_title=g["gap_title"][:400],
            description=g["description"],
            why_it_matters=g["why_it_matters"],
            supporting_papers=g["supporting_papers"],
            future_directions=g["future_directions"],
            research_questions=g["research_questions"],
        )
        db.add(record)
        created.append(record)
    db.commit()
    for r in created:
        db.refresh(r)
    return created


@router.get("/{project_id}", response_model=List[ResearchGapOut])
def list_gaps(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    return (
        db.query(ResearchGap)
        .filter(
            ResearchGap.project_id == project_id,
            ResearchGap.user_id == current_user.id,
        )
        .order_by(ResearchGap.created_at.desc())
        .all()
    )
