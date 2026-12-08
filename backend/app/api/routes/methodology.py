from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.methodology_agent import methodology_agent
from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import (
    MethodologyRecommendation,
    PaperSummary,
    ResearchGap,
    TopicRecommendation,
    User,
)
from app.schemas.schemas import (
    MethodologyOut,
    MethodologyRequest,
    TopicRecommendRequest,
    TopicRecommendationOut,
)
from app.services.groq_service import GroqAPIError, GroqConfigError

router = APIRouter(prefix="/api/methodology", tags=["Methodology & Topic Recommendations"])


@router.post("/recommend", response_model=MethodologyOut)
async def recommend_methodology(
    payload: MethodologyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, payload.project_id, current_user.id)

    gaps_query = db.query(ResearchGap).filter(
        ResearchGap.project_id == project.id,
        ResearchGap.user_id == current_user.id,
    )
    if payload.gap_ids:
        gaps_query = gaps_query.filter(ResearchGap.id.in_(payload.gap_ids))
    gaps = gaps_query.order_by(ResearchGap.created_at.desc()).all()

    gaps_dicts = [
        {
            "gap_title": g.gap_title,
            "description": g.description,
            "research_questions": g.research_questions,
        }
        for g in gaps
    ]

    try:
        res = await methodology_agent.recommend_methodology(
            topic=project.topic,
            domain=project.domain,
            gaps=gaps_dicts,
            focus_note=payload.focus_note,
        )
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except (GroqAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    record = MethodologyRecommendation(
        project_id=project.id,
        user_id=current_user.id,
        recommended_methodology=res["recommended_methodology"][:300],
        approach_type=res["approach_type"][:100],
        research_design=res["research_design"],
        data_collection_approach=res["data_collection_approach"],
        suggested_datasets=res["suggested_datasets"],
        algorithms_and_models=res["algorithms_and_models"],
        tools_and_technologies=res["tools_and_technologies"],
        evaluation_metrics=res["evaluation_metrics"],
        expected_challenges=res["expected_challenges"],
        rationale=res["rationale"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/{project_id}", response_model=List[MethodologyOut])
def list_methodologies(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    return (
        db.query(MethodologyRecommendation)
        .filter(
            MethodologyRecommendation.project_id == project_id,
            MethodologyRecommendation.user_id == current_user.id,
        )
        .order_by(MethodologyRecommendation.created_at.desc())
        .all()
    )


@router.post("/topics/recommend", response_model=List[TopicRecommendationOut])
async def recommend_topics(
    payload: TopicRecommendRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, payload.project_id, current_user.id)
    gaps = (
        db.query(ResearchGap)
        .filter(ResearchGap.project_id == project.id, ResearchGap.user_id == current_user.id)
        .all()
    )
    summaries = (
        db.query(PaperSummary)
        .filter(PaperSummary.project_id == project.id, PaperSummary.user_id == current_user.id)
        .all()
    )

    try:
        topics = await methodology_agent.recommend_topics(
            domain=project.domain,
            current_topic=project.topic,
            gaps=[{"gap_title": g.gap_title, "description": g.description} for g in gaps],
            summaries=[{"title": s.title} for s in summaries],
        )
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except (GroqAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    created: List[TopicRecommendation] = []
    for t in topics:
        rec = TopicRecommendation(
            project_id=project.id,
            user_id=current_user.id,
            title=t["title"][:500],
            relevance_explanation=t["relevance_explanation"],
            related_gaps=t["related_gaps"],
            research_questions=t["research_questions"],
            recommended_methodologies=t["recommended_methodologies"],
        )
        db.add(rec)
        created.append(rec)
    db.commit()
    for c in created:
        db.refresh(c)
    return created


@router.get("/topics/{project_id}", response_model=List[TopicRecommendationOut])
def list_recommended_topics(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    return (
        db.query(TopicRecommendation)
        .filter(
            TopicRecommendation.project_id == project_id,
            TopicRecommendation.user_id == current_user.id,
        )
        .order_by(TopicRecommendation.created_at.desc())
        .all()
    )
