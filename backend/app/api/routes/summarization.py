from typing import List
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.agents.summarization_agent import summarization_agent
from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import (
    ChatMessage,
    Citation,
    PaperSummary,
    ResearchPaper,
    ResearchProject,
    UploadedDocument,
    User,
)
from app.schemas.schemas import PaperSummaryOut, SummarizeRequest, UploadedDocumentOut
from app.services.groq_service import GroqAPIError, GroqConfigError
from app.services.pdf_service import (
    delete_pdf_file,
    extract_pdf_pages_and_chunks_from_bytes,
    validate_and_save_pdf,
)

router = APIRouter(prefix="/api/summarization", tags=["Summarization & PDF Upload"])


@router.post("/upload", response_model=UploadedDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_pdf(
    project_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, project_id, current_user.id)
    file_bytes = await file.read()

    try:
        extracted = extract_pdf_pages_and_chunks_from_bytes(file_bytes)
        safe_name, file_path = validate_and_save_pdf(
            file_bytes=file_bytes,
            original_filename=file.filename or "document.pdf",
            user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # Also register as a ResearchPaper entry (source='uploaded') for seamless comparison/citations
    paper_record = ResearchPaper(
        project_id=project.id,
        user_id=current_user.id,
        title=(file.filename or "Uploaded Paper").rsplit(".", 1)[0][:600],
        authors=[],
        abstract=extracted["extracted_text"][:1000],
        source="uploaded",
        relevance_score=1.0,
        is_saved=True,
    )
    db.add(paper_record)
    db.commit()
    db.refresh(paper_record)

    doc_record = UploadedDocument(
        project_id=project.id,
        user_id=current_user.id,
        paper_id=paper_record.id,
        filename=safe_name,
        original_filename=file.filename or safe_name,
        file_path=file_path,
        file_size=len(file_bytes),
        page_count=extracted["page_count"],
        extracted_text=extracted["extracted_text"],
        chunks_json=extracted["chunks"],
    )
    db.add(doc_record)
    db.commit()
    db.refresh(doc_record)
    return doc_record


@router.get("/documents/{project_id}", response_model=List[UploadedDocumentOut])
def list_uploaded_documents(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    return (
        db.query(UploadedDocument)
        .filter(
            UploadedDocument.project_id == project_id,
            UploadedDocument.user_id == current_user.id,
        )
        .order_by(UploadedDocument.created_at.desc())
        .all()
    )


@router.delete("/documents/{document_id}")
def delete_uploaded_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(UploadedDocument).filter(UploadedDocument.id == document_id).first()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded document not found.",
        )

    if doc.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete this document.",
        )

    project = (
        db.query(ResearchProject)
        .filter(
            ResearchProject.id == doc.project_id,
            ResearchProject.user_id == current_user.id,
        )
        .first()
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete documents in this project.",
        )

    file_path = doc.file_path
    safe_filename = doc.filename
    original_filename = doc.original_filename
    paper_id = doc.paper_id

    try:
        # Remove summaries specifically tied to this uploaded document
        db.query(PaperSummary).filter(
            PaperSummary.document_id == doc.id,
            PaperSummary.user_id == current_user.id,
        ).delete(synchronize_session=False)

        # Clean document ID reference from project chat messages
        chat_messages = (
            db.query(ChatMessage)
            .filter(
                ChatMessage.project_id == doc.project_id,
                ChatMessage.user_id == current_user.id,
            )
            .all()
        )
        for msg in chat_messages:
            if msg.document_ids and doc.id in msg.document_ids:
                msg.document_ids = [did for did in msg.document_ids if did != doc.id]

        # Delete the UploadedDocument record (including extracted_text & chunks_json)
        db.delete(doc)
        db.flush()

        # Remove the companion uploaded ResearchPaper and its dependent citations/summaries
        if paper_id is not None:
            other_refs = (
                db.query(UploadedDocument)
                .filter(
                    UploadedDocument.paper_id == paper_id,
                    UploadedDocument.id != document_id,
                )
                .count()
            )
            if other_refs == 0:
                db.query(PaperSummary).filter(
                    PaperSummary.paper_id == paper_id,
                    PaperSummary.user_id == current_user.id,
                ).delete(synchronize_session=False)
                db.query(Citation).filter(
                    Citation.paper_id == paper_id,
                    Citation.user_id == current_user.id,
                ).delete(synchronize_session=False)
                db.query(ResearchPaper).filter(
                    ResearchPaper.id == paper_id,
                    ResearchPaper.user_id == current_user.id,
                    ResearchPaper.source == "uploaded",
                ).delete(synchronize_session=False)

        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while deleting document: {exc}",
        )

    file_deleted = False
    file_warning = None
    try:
        file_deleted = delete_pdf_file(
            file_path=file_path,
            filename=safe_filename,
            user_id=current_user.id,
        )
    except OSError as exc:
        file_warning = f"Document record deleted, but physical file cleanup failed: {exc}"

    return {
        "deleted": True,
        "document_id": document_id,
        "original_filename": original_filename,
        "file_deleted": file_deleted,
        "warning": file_warning,
    }


@router.post("/summarize", response_model=PaperSummaryOut)
async def summarize_paper(
    payload: SummarizeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_owned_project(db, payload.project_id, current_user.id)

    title = payload.title or "Untitled Paper"
    content = (payload.text or "").strip()
    paper_id = payload.paper_id
    document_id = payload.document_id

    if document_id:
        doc = (
            db.query(UploadedDocument)
            .filter(
                UploadedDocument.id == document_id,
                UploadedDocument.project_id == project.id,
                UploadedDocument.user_id == current_user.id,
            )
            .first()
        )
        if not doc:
            raise HTTPException(status_code=404, detail="Uploaded document not found.")
        title = doc.original_filename.rsplit(".", 1)[0]
        content = doc.extracted_text
        paper_id = paper_id or doc.paper_id

        if not payload.force:
            existing_doc_summary = (
                db.query(PaperSummary)
                .filter(
                    PaperSummary.project_id == project.id,
                    PaperSummary.user_id == current_user.id,
                    PaperSummary.document_id == document_id,
                )
                .order_by(PaperSummary.created_at.desc(), PaperSummary.id.desc())
                .first()
            )
            if existing_doc_summary:
                return existing_doc_summary
    elif paper_id:
        paper = (
            db.query(ResearchPaper)
            .filter(
                ResearchPaper.id == paper_id,
                ResearchPaper.project_id == project.id,
                ResearchPaper.user_id == current_user.id,
            )
            .first()
        )
        if not paper:
            raise HTTPException(status_code=404, detail="Research paper not found.")

        if not payload.force:
            existing_paper_summary = (
                db.query(PaperSummary)
                .filter(
                    PaperSummary.project_id == project.id,
                    PaperSummary.user_id == current_user.id,
                    PaperSummary.paper_id == paper_id,
                )
                .order_by(PaperSummary.created_at.desc(), PaperSummary.id.desc())
                .first()
            )
            if existing_paper_summary:
                return existing_paper_summary

        title = paper.title
        content = (
            f"Title: {paper.title}\n"
            f"Authors: {', '.join(paper.authors or [])}\n"
            f"Year: {paper.publication_year or 'Unknown'}\n"
            f"Abstract: {paper.abstract or 'No abstract available.'}"
        )

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Provide a paper_id, document_id, or raw paper text to summarize.",
        )

    try:
        sdata = await summarization_agent.summarize_text(title=title, content=content)
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except (GroqAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    summary = PaperSummary(
        project_id=project.id,
        user_id=current_user.id,
        paper_id=paper_id,
        document_id=document_id,
        title=title[:600],
        research_objective=sdata["research_objective"],
        problem_statement=sdata["problem_statement"],
        methodology=sdata["methodology"],
        dataset=sdata["dataset"],
        algorithms=sdata["algorithms"],
        key_findings=sdata["key_findings"],
        results=sdata["results"],
        limitations=sdata["limitations"],
        conclusion=sdata["conclusion"],
        raw_structured_json=sdata,
    )
    db.add(summary)
    db.commit()
    db.refresh(summary)
    return summary


@router.get("/project/{project_id}", response_model=List[PaperSummaryOut])
def list_project_summaries(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    get_owned_project(db, project_id, current_user.id)
    return (
        db.query(PaperSummary)
        .filter(
            PaperSummary.project_id == project_id,
            PaperSummary.user_id == current_user.id,
        )
        .order_by(PaperSummary.created_at.desc())
        .all()
    )
