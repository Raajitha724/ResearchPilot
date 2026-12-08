import asyncio
import os
import sys
import tempfile

# Point test DB to an isolated temp SQLite file before importing app
TEMP_DB_FD, TEMP_DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(TEMP_DB_FD)
os.environ["DATABASE_URL"] = f"sqlite:///{TEMP_DB_PATH.replace(os.sep, '/')}"
os.environ["SECRET_KEY"] = "test-secret-key-for-researchpilot-e2e"

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import fitz  # PyMuPDF
import httpx

from app.database.session import SessionLocal, init_db
from app.main import app
from app.models.models import (
    ChatMessage,
    Citation,
    GeneratedReport,
    PaperSummary,
    ResearchPaper,
    UploadedDocument,
)
from app.services.pdf_service import retrieve_relevant_chunks


def create_sample_pdf_bytes() -> bytes:
    doc = fitz.open()
    page1 = doc.new_page()
    page1.insert_text(
        (72, 72),
        "Generative AI in Clinical Triage: A Systematic Study.\n"
        "Abstract: This paper investigates large language models for emergency triage.\n"
        "Methodology: We evaluated transformer models using retrospective EHR datasets.",
    )
    page2 = doc.new_page()
    page2.insert_text(
        (72, 72),
        "Results and Limitations: Accuracy reached 87.4% on MIMIC-IV subsets.\n"
        "Major limitations include hallucination risks and lack of prospective clinical trials.",
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


async def run_tests():
    init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Health check
        r = await client.get("/api/health")
        assert r.status_code == 200, r.text
        health = r.json()
        assert health["status"] == "ok"
        print("[PASS] /api/health")

        # 2. Register user 1 & user 2
        r = await client.post(
            "/api/auth/register",
            json={
                "full_name": "Dr. Alice Researcher",
                "email": "alice@example.edu",
                "password": "password123",
                "institution": "Test University",
                "research_interests": "Clinical AI",
            },
        )
        assert r.status_code == 201, r.text
        token1 = r.json()["access_token"]
        headers1 = {"Authorization": f"Bearer {token1}"}

        # Duplicate registration check
        r_dup = await client.post(
            "/api/auth/register",
            json={
                "full_name": "Duplicate",
                "email": "alice@example.edu",
                "password": "password123",
            },
        )
        assert r_dup.status_code == 400

        # Login check
        r_login = await client.post(
            "/api/auth/login",
            json={"email": "alice@example.edu", "password": "password123"},
        )
        assert r_login.status_code == 200
        assert r_login.json()["user"]["email"] == "alice@example.edu"

        # Profile update
        r_me = await client.put(
            "/api/auth/me",
            headers=headers1,
            json={"institution": "Updated Institute"},
        )
        assert r_me.status_code == 200
        assert r_me.json()["institution"] == "Updated Institute"

        # Register user 2 for isolation check
        r2 = await client.post(
            "/api/auth/register",
            json={
                "full_name": "Bob Researcher",
                "email": "bob@example.edu",
                "password": "password123",
            },
        )
        assert r2.status_code == 201
        headers2 = {"Authorization": f"Bearer {r2.json()['access_token']}"}
        print("[PASS] Auth register, login, profile update, duplicate rejection")

        # 3. Project CRUD & Isolation
        r_proj = await client.post(
            "/api/projects",
            headers=headers1,
            json={
                "title": "GenAI Healthcare Study",
                "topic": "Generative AI in Clinical Triage",
                "objectives": "Evaluate safety and accuracy of clinical LLMs.",
                "keywords": ["generative AI", "healthcare", "triage"],
                "domain": "Healthcare & Biomedical Sciences",
            },
        )
        assert r_proj.status_code == 201, r_proj.text
        project_id = r_proj.json()["id"]

        # Bob must NOT be able to access Alice's project
        r_iso = await client.get(f"/api/projects/{project_id}", headers=headers2)
        assert r_iso.status_code == 404

        # Update project
        r_upd = await client.put(
            f"/api/projects/{project_id}",
            headers=headers1,
            json={"title": "GenAI Healthcare Study v2"},
        )
        assert r_upd.status_code == 200
        assert r_upd.json()["title"] == "GenAI Healthcare Study v2"
        print("[PASS] Project CRUD & cross-user isolation")

        # 4. PDF Upload, Extraction & Chunk Retrieval
        pdf_bytes = create_sample_pdf_bytes()
        r_up = await client.post(
            "/api/summarization/upload",
            headers=headers1,
            data={"project_id": str(project_id)},
            files={"file": ("clinical_triage.pdf", pdf_bytes, "application/pdf")},
        )
        assert r_up.status_code == 201, r_up.text
        doc_data = r_up.json()
        assert doc_data["page_count"] == 2
        assert "MIMIC-IV" in doc_data["extracted_text"]

        # Invalid file rejection
        r_bad = await client.post(
            "/api/summarization/upload",
            headers=headers1,
            data={"project_id": str(project_id)},
            files={"file": ("notes.txt", b"not a pdf", "text/plain")},
        )
        assert r_bad.status_code == 400

        # Verify retrieval engine returns Page 2 for limitations query
        db = SessionLocal()
        try:
            doc_obj = db.query(UploadedDocument).filter(UploadedDocument.id == doc_data["id"]).first()
            chunks = retrieve_relevant_chunks(
                "What are the major limitations and MIMIC-IV results?", [doc_obj], top_k=2
            )
            assert len(chunks) >= 1
            assert chunks[0]["page_number"] == 2
        finally:
            db.close()
        print("[PASS] PDF upload, validation, PyMuPDF extraction & BM25 chunk retrieval")

        # 5. Citations Generation
        db = SessionLocal()
        try:
            paper = ResearchPaper(
                project_id=project_id,
                user_id=r_login.json()["user"]["id"],
                title="Transformer Models for Clinical Decision Support",
                authors=["Jane Smith", "John Doe"],
                abstract="A study on clinical transformers.",
                publication_year=2024,
                doi="10.1000/test.doi.2024",
                url="https://doi.org/10.1000/test.doi.2024",
                source="semantic_scholar",
                relevance_score=0.95,
                is_saved=True,
            )
            db.add(paper)
            db.commit()
        finally:
            db.close()

        r_cit = await client.post(
            "/api/citations/generate",
            headers=headers1,
            json={"project_id": project_id},
        )
        assert r_cit.status_code == 200, r_cit.text
        cits = r_cit.json()["citations"]
        assert len(cits) >= 1
        assert any("10.1000/test.doi.2024" in c["ieee_text"] for c in cits)
        assert any("@article" in c["bibtex_text"] for c in cits)
        print("[PASS] Citation generation (IEEE, APA, MLA, BibTeX)")

        # 6. Report Edit & PDF / DOCX Export
        db = SessionLocal()
        try:
            rep = GeneratedReport(
                project_id=project_id,
                user_id=r_login.json()["user"]["id"],
                title="Clinical GenAI Evaluation Report",
                sections_json={
                    "title": "Clinical GenAI Evaluation Report",
                    "abstract": "Test abstract content.",
                    "introduction": "Test introduction.",
                    "problem_statement": "Test problem.",
                    "research_objectives": "Test objectives.",
                    "literature_review": "Test literature.",
                    "comparative_analysis": "Test comparison.",
                    "identified_research_gaps": "Potential gap in prospective validation.",
                    "proposed_methodology": "[AI-Recommended] Mixed-method evaluation.",
                    "expected_outcomes": "[AI-Projected] Improved triage safety.",
                    "limitations": "Limited sample.",
                    "conclusion": "Test conclusion.",
                    "references": "[1] Smith, J., & Doe, J. (2024).",
                },
            )
            db.add(rep)
            db.commit()
            db.refresh(rep)
            report_id = rep.id
        finally:
            db.close()

        r_pdf = await client.get(f"/api/reports/download/{report_id}?format=pdf", headers=headers1)
        assert r_pdf.status_code == 200
        assert r_pdf.content[:5] == b"%PDF-"

        r_docx = await client.get(f"/api/reports/download/{report_id}?format=docx", headers=headers1)
        assert r_docx.status_code == 200
        assert r_docx.content[:2] == b"PK"
        print("[PASS] Report PDF (ReportLab) & DOCX (python-docx) export")

        # 7. PDF Deletion Tests (ownership, duplicate filenames, cascading records, missing file)
        # Upload two PDFs with identical filenames
        r_dup1 = await client.post(
            "/api/summarization/upload",
            headers=headers1,
            data={"project_id": str(project_id)},
            files={"file": ("duplicate_paper.pdf", pdf_bytes, "application/pdf")},
        )
        assert r_dup1.status_code == 201
        dup1_id = r_dup1.json()["id"]

        r_dup2 = await client.post(
            "/api/summarization/upload",
            headers=headers1,
            data={"project_id": str(project_id)},
            files={"file": ("duplicate_paper.pdf", pdf_bytes, "application/pdf")},
        )
        assert r_dup2.status_code == 201
        dup2_id = r_dup2.json()["id"]

        # Create document-linked summary, citation, and chat reference for dup1
        db = SessionLocal()
        try:
            dup1_obj = db.query(UploadedDocument).filter(UploadedDocument.id == dup1_id).first()
            dup2_obj = db.query(UploadedDocument).filter(UploadedDocument.id == dup2_id).first()
            dup1_path = dup1_obj.file_path
            dup2_path = dup2_obj.file_path
            dup1_paper_id = dup1_obj.paper_id
            assert os.path.isfile(dup1_path)
            assert os.path.isfile(dup2_path)
            assert dup1_path != dup2_path

            user1_id = r_login.json()["user"]["id"]
            db.add(
                PaperSummary(
                    project_id=project_id,
                    user_id=user1_id,
                    paper_id=dup1_paper_id,
                    document_id=dup1_id,
                    title="duplicate_paper",
                    research_objective="Test objective",
                )
            )
            db.add(
                Citation(
                    project_id=project_id,
                    user_id=user1_id,
                    paper_id=dup1_paper_id,
                    paper_title="duplicate_paper",
                    ieee_text="Test IEEE",
                    apa_text="Test APA",
                    mla_text="Test MLA",
                )
            )
            db.add(
                ChatMessage(
                    project_id=project_id,
                    user_id=user1_id,
                    document_ids=[dup1_id, dup2_id],
                    role="user",
                    content="Compare papers",
                )
            )
            db.commit()
        finally:
            db.close()

        # Unauthorized deletion by Bob must fail with 403 and keep file intact
        r_unauth = await client.delete(f"/api/summarization/documents/{dup1_id}", headers=headers2)
        assert r_unauth.status_code == 403
        assert os.path.isfile(dup1_path)

        # Missing document ID must return 404
        r_missing = await client.delete("/api/summarization/documents/999999", headers=headers1)
        assert r_missing.status_code == 404

        # Delete ONLY dup1 by ID
        r_del1 = await client.delete(f"/api/summarization/documents/{dup1_id}", headers=headers1)
        assert r_del1.status_code == 200, r_del1.text
        assert r_del1.json()["deleted"] is True
        assert r_del1.json()["file_deleted"] is True
        assert not os.path.isfile(dup1_path)
        assert os.path.isfile(dup2_path)  # Same-named second file untouched!

        db = SessionLocal()
        try:
            assert db.query(UploadedDocument).filter(UploadedDocument.id == dup1_id).first() is None
            assert db.query(UploadedDocument).filter(UploadedDocument.id == dup2_id).first() is not None
            assert db.query(PaperSummary).filter(PaperSummary.document_id == dup1_id).count() == 0
            assert db.query(ResearchPaper).filter(ResearchPaper.id == dup1_paper_id).first() is None
            msg = db.query(ChatMessage).filter(ChatMessage.project_id == project_id).first()
            assert msg.document_ids == [dup2_id]
        finally:
            db.close()

        # Graceful handling when physical file is already missing on disk
        os.remove(dup2_path)
        r_del2 = await client.delete(f"/api/summarization/documents/{dup2_id}", headers=headers1)
        assert r_del2.status_code == 200, r_del2.text
        assert r_del2.json()["deleted"] is True
        assert r_del2.json()["file_deleted"] is False

        # Clean up initial clinical_triage.pdf via DELETE endpoint too
        r_del_init = await client.delete(
            f"/api/summarization/documents/{doc_data['id']}", headers=headers1
        )
        assert r_del_init.status_code == 200
        print("[PASS] PDF deletion (auth 403, missing 404, duplicate filename isolation, DB & file cleanup)")

        # 8. Graceful 503 check when GROQ_API_KEY is missing
        if not health["groq_configured"]:
            r_sup = await client.post(
                "/api/research/start",
                headers=headers1,
                json={"project_id": project_id, "query": "Generative AI in healthcare"},
            )
            assert r_sup.status_code == 503
            assert "GROQ_API_KEY" in r_sup.json()["detail"]
            print("[PASS] Missing GROQ_API_KEY returns clear HTTP 503 instruction")

        # 9. Dashboard stats & project delete
        r_dash = await client.get("/api/projects/dashboard/stats", headers=headers1)
        assert r_dash.status_code == 200
        assert r_dash.json()["stats"]["total_projects"] == 1

        r_del = await client.delete(f"/api/projects/{project_id}", headers=headers1)
        assert r_del.status_code == 204
        print("[PASS] Dashboard stats & project deletion")

    # Dispose SQLAlchemy engine so Windows temp file can be deleted cleanly
    from app.database.session import engine

    engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(TEMP_DB_PATH + suffix)
        except OSError:
            pass
    print("\nALL E2E BACKEND TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(run_tests())
