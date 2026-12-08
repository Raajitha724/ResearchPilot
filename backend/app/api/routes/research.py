from typing import List
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.supervisor_agent import supervisor_agent
from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import AgentExecutionLog, ResearchSession, User
from app.schemas.schemas import ResearchSessionOut, ResearchStartRequest
from app.services.groq_service import GroqConfigError, groq_service

router = APIRouter(prefix="/api/research", tags=["Supervisor Research"])


def _serialize_session(db: Session, session: ResearchSession) -> ResearchSessionOut:
    logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.session_id == session.id)
        .order_by(AgentExecutionLog.step_number.asc())
        .all()
    )
    return ResearchSessionOut(
        id=session.id,
        project_id=session.project_id,
        query=session.query,
        status=session.status,
        execution_plan=session.execution_plan or [],
        shared_state=session.shared_state or {},
        current_step=session.current_step,
        error_message=session.error_message,
        started_at=session.started_at,
        completed_at=session.completed_at,
        created_at=session.created_at,
        agent_logs=logs,
    )


@router.post("/start", response_model=ResearchSessionOut, status_code=status.HTTP_202_ACCEPTED)
async def start_research(
    payload: ResearchStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        groq_service.ensure_configured()
    except GroqConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )

    project = get_owned_project(db, payload.project_id, current_user.id)
    session = supervisor_agent.initialize_session(
        db=db,
        project=project,
        user_id=current_user.id,
        query=payload.query.strip(),
    )

    background_tasks.add_task(
        supervisor_agent.execute_session,
        session.id,
        payload.max_papers,
        payload.include_sources,
    )

    return _serialize_session(db, session)


@router.get("/project/{project_id}", response_model=List[ResearchSessionOut])
def list_project_sessions(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    sessions = (
        db.query(ResearchSession)
        .filter(
            ResearchSession.project_id == project_id,
            ResearchSession.user_id == current_user.id,
        )
        .order_by(ResearchSession.created_at.desc())
        .all()
    )
    return [_serialize_session(db, s) for s in sessions]


@router.get("/{session_id}", response_model=ResearchSessionOut)
def get_research_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = (
        db.query(ResearchSession)
        .filter(ResearchSession.id == session_id, ResearchSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Research session not found.")
    return _serialize_session(db, session)


@router.get("/{session_id}/status", response_model=ResearchSessionOut)
def get_research_status(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_research_session(session_id, db, current_user)


@router.post("/{session_id}/retry", response_model=ResearchSessionOut)
async def retry_research_session(
    session_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        groq_service.ensure_configured()
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    session = (
        db.query(ResearchSession)
        .filter(ResearchSession.id == session_id, ResearchSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Research session not found.")
    if session.status == "running":
        raise HTTPException(status_code=400, detail="Research session is already running.")

    # Reset failed/pending logs for clean re-run
    logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.session_id == session.id)
        .all()
    )
    for log in logs:
        log.status = "pending"
        log.error_message = None
        log.output_summary = ""
        log.started_at = None
        log.completed_at = None
        log.duration_ms = None
    session.status = "pending"
    session.error_message = None
    session.current_step = "Retrying Supervisor workflow"
    db.commit()

    background_tasks.add_task(supervisor_agent.execute_session, session.id)
    return _serialize_session(db, session)
