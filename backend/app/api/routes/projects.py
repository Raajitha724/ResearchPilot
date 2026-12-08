from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import (
    AgentExecutionLog,
    GeneratedReport,
    PaperSummary,
    ResearchPaper,
    ResearchProject,
    ResearchSession,
    User,
)
from app.schemas.schemas import ProjectCreate, ProjectOut, ProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["Projects"])


def get_owned_project(db: Session, project_id: int, user_id: int) -> ResearchProject:
    project = (
        db.query(ResearchProject)
        .filter(ResearchProject.id == project_id, ResearchProject.user_id == user_id)
        .first()
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found.",
        )
    return project


@router.get("/dashboard/stats")
def dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    total_projects = (
        db.query(ResearchProject).filter(ResearchProject.user_id == current_user.id).count()
    )
    total_papers = (
        db.query(ResearchPaper).filter(ResearchPaper.user_id == current_user.id).count()
    )
    total_summaries = (
        db.query(PaperSummary).filter(PaperSummary.user_id == current_user.id).count()
    )
    total_reports = (
        db.query(GeneratedReport).filter(GeneratedReport.user_id == current_user.id).count()
    )

    recent_projects = (
        db.query(ResearchProject)
        .filter(ResearchProject.user_id == current_user.id)
        .order_by(ResearchProject.updated_at.desc())
        .limit(5)
        .all()
    )
    recent_sessions = (
        db.query(ResearchSession)
        .filter(ResearchSession.user_id == current_user.id)
        .order_by(ResearchSession.created_at.desc())
        .limit(6)
        .all()
    )
    recent_logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.user_id == current_user.id)
        .order_by(AgentExecutionLog.id.desc())
        .limit(8)
        .all()
    )

    return {
        "stats": {
            "total_projects": total_projects,
            "total_papers": total_papers,
            "total_summaries": total_summaries,
            "total_reports": total_reports,
        },
        "recent_projects": [ProjectOut.model_validate(p) for p in recent_projects],
        "recent_sessions": [
            {
                "id": s.id,
                "project_id": s.project_id,
                "query": s.query,
                "status": s.status,
                "current_step": s.current_step,
                "created_at": s.created_at,
            }
            for s in recent_sessions
        ],
        "recent_activities": [
            {
                "id": l.id,
                "session_id": l.session_id,
                "agent_name": l.agent_name,
                "task_description": l.task_description,
                "status": l.status,
                "output_summary": l.output_summary,
                "completed_at": l.completed_at,
            }
            for l in recent_logs
        ],
    }


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cleaned_keywords = [k.strip() for k in payload.keywords if k and k.strip()]
    project = ResearchProject(
        user_id=current_user.id,
        title=payload.title.strip(),
        topic=payload.topic.strip(),
        objectives=payload.objectives.strip(),
        keywords=cleaned_keywords,
        domain=payload.domain.strip(),
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=List[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(ResearchProject)
        .filter(ResearchProject.user_id == current_user.id)
        .order_by(ResearchProject.updated_at.desc())
        .all()
    )


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_owned_project(db, project_id, current_user.id)


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, project_id, current_user.id)
    if payload.title is not None:
        project.title = payload.title.strip()
    if payload.topic is not None:
        project.topic = payload.topic.strip()
    if payload.objectives is not None:
        project.objectives = payload.objectives.strip()
    if payload.keywords is not None:
        project.keywords = [k.strip() for k in payload.keywords if k and k.strip()]
    if payload.domain is not None:
        project.domain = payload.domain.strip()
    if payload.status is not None:
        project.status = payload.status.strip()

    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, project_id, current_user.id)
    db.delete(project)
    db.commit()
    return None
