import re
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.agents.citation_agent import citation_agent
from app.agents.report_agent import report_agent
from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import (
    Citation,
    GeneratedReport,
    MethodologyRecommendation,
    PaperSummary,
    ResearchGap,
    ResearchPaper,
    User,
)
from app.schemas.schemas import (
    ReportGenerateRequest,
    ReportOut,
    ReportSectionRegenerateRequest,
    ReportUpdateRequest,
)
from app.services.export_service import generate_docx_report_bytes, generate_pdf_report_bytes
from app.services.groq_service import GroqAPIError, GroqConfigError

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.post("/generate", response_model=ReportOut)
async def generate_report(
    payload: ReportGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, payload.project_id, current_user.id)

    summaries = (
        db.query(PaperSummary)
        .filter(PaperSummary.project_id == project.id, PaperSummary.user_id == current_user.id)
        .all()
    )
    gaps = (
        db.query(ResearchGap)
        .filter(ResearchGap.project_id == project.id, ResearchGap.user_id == current_user.id)
        .all()
    )
    methodology = (
        db.query(MethodologyRecommendation)
        .filter(
            MethodologyRecommendation.project_id == project.id,
            MethodologyRecommendation.user_id == current_user.id,
        )
        .order_by(MethodologyRecommendation.id.desc())
        .first()
    )
    citations = (
        db.query(Citation)
        .filter(Citation.project_id == project.id, Citation.user_id == current_user.id)
        .all()
    )

    # Auto-format citations from project papers if none generated yet
    if not citations:
        papers = (
            db.query(ResearchPaper)
            .filter(ResearchPaper.project_id == project.id, ResearchPaper.user_id == current_user.id)
            .all()
        )
        cites_dicts = [
            citation_agent.format_paper_citation(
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
            )
            for p in papers
        ]
    else:
        cites_dicts = [
            {
                "paper_title": c.paper_title,
                "ieee_text": c.ieee_text,
                "apa_text": c.apa_text,
            }
            for c in citations
        ]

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
    gaps_dicts = [
        {
            "gap_title": g.gap_title,
            "description": g.description,
            "why_it_matters": g.why_it_matters,
            "research_questions": g.research_questions,
        }
        for g in gaps
    ]
    meth_dict = (
        {
            "recommended_methodology": methodology.recommended_methodology,
            "approach_type": methodology.approach_type,
            "research_design": methodology.research_design,
            "data_collection_approach": methodology.data_collection_approach,
            "suggested_datasets": methodology.suggested_datasets,
            "algorithms_and_models": methodology.algorithms_and_models,
            "evaluation_metrics": methodology.evaluation_metrics,
            "rationale": methodology.rationale,
        }
        if methodology
        else {}
    )

    try:
        sections = await report_agent.generate_report(
            project_title=payload.title or project.title,
            topic=project.topic,
            objectives=project.objectives,
            domain=project.domain,
            summaries=summaries_dicts,
            gaps=gaps_dicts,
            methodology=meth_dict,
            citations=cites_dicts,
        )
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except (GroqAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    report = GeneratedReport(
        project_id=project.id,
        user_id=current_user.id,
        session_id=payload.session_id,
        title=payload.title or sections.get("title") or project.title,
        sections_json=sections,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@router.get("/{project_id}", response_model=List[ReportOut])
def list_reports(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    return (
        db.query(GeneratedReport)
        .filter(
            GeneratedReport.project_id == project_id,
            GeneratedReport.user_id == current_user.id,
        )
        .order_by(GeneratedReport.updated_at.desc())
        .all()
    )


@router.put("/{report_id}", response_model=ReportOut)
def update_report(
    report_id: int,
    payload: ReportUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = (
        db.query(GeneratedReport)
        .filter(GeneratedReport.id == report_id, GeneratedReport.user_id == current_user.id)
        .first()
    )
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")

    if payload.title is not None:
        report.title = payload.title.strip()
    if payload.sections_json is not None:
        report.sections_json = payload.sections_json

    db.commit()
    db.refresh(report)
    return report


@router.post("/{report_id}/regenerate-section", response_model=ReportOut)
async def regenerate_report_section(
    report_id: int,
    payload: ReportSectionRegenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = (
        db.query(GeneratedReport)
        .filter(GeneratedReport.id == report_id, GeneratedReport.user_id == current_user.id)
        .first()
    )
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")

    try:
        new_content = await report_agent.regenerate_section(
            report_title=report.title,
            section_key=payload.section_key,
            current_sections=report.sections_json or {},
            instructions=payload.instructions,
        )
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except (GroqAPIError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    updated_sections = dict(report.sections_json or {})
    updated_sections[payload.section_key] = new_content
    report.sections_json = updated_sections
    db.commit()
    db.refresh(report)
    return report


@router.get("/download/{report_id}")
def download_report(
    report_id: int,
    format: str = Query("pdf", pattern="^(pdf|docx)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    report = (
        db.query(GeneratedReport)
        .filter(GeneratedReport.id == report_id, GeneratedReport.user_id == current_user.id)
        .first()
    )
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")

    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", report.title or "research_report").strip("_")[:60]
    if format == "docx":
        data = generate_docx_report_bytes(report.title, report.sections_json or {})
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}.docx"'},
        )

    data = generate_pdf_report_bytes(report.title, report.sections_json or {})
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}.pdf"'},
    )
