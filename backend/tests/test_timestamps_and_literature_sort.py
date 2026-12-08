import asyncio
from datetime import datetime
import os
import sys
import tempfile
from unittest.mock import patch

import fitz
import httpx

TEMP_DB_FD, TEMP_DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(TEMP_DB_FD)
os.environ["DATABASE_URL"] = f"sqlite:///{TEMP_DB_PATH.replace(os.sep, '/')}"
os.environ["SECRET_KEY"] = "test-secret-key-timestamps-sort"

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.database.session import SessionLocal, engine, init_db
from app.main import app
from app.models.models import PaperSummary, ResearchPaper, UploadedDocument
from app.services.research_apis import search_arxiv, search_semantic_scholar


def _create_pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Sample research paper text for IST timestamp testing.")
    raw = doc.tobytes()
    doc.close()
    return raw


async def test_api_parsing():
    sample_arxiv_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry>
        <id>http://arxiv.org/abs/2511.01234v1</id>
        <published>2025-11-15T14:22:10Z</published>
        <title>Deep Learning for Medical Image Analysis</title>
        <summary>Medical imaging transformer study.</summary>
        <author><name>Alice Author</name></author>
        <link rel="alternate" type="text/html" href="https://arxiv.org/abs/2511.01234v1"/>
      </entry>
    </feed>"""

    async def fake_arxiv_get(self, url, params=None, **kwargs):
        return httpx.Response(
            200,
            text=sample_arxiv_xml,
            request=httpx.Request("GET", url),
        )

    with patch.object(httpx.AsyncClient, "get", new=fake_arxiv_get):
        arxiv_papers, err = await search_arxiv("medical image", max_results=5)
        assert err is None
        assert len(arxiv_papers) == 1
        assert arxiv_papers[0]["publication_date"] == "2025-11-15"
        assert arxiv_papers[0]["publication_year"] == 2025

    sample_s2_json = {
        "data": [
            {
                "paperId": "s2-1",
                "title": "Clinical NLP Full Date Paper",
                "abstract": "Abstract 1",
                "authors": [{"name": "Bob Researcher"}],
                "year": 2024,
                "publicationDate": "2024-06-03",
                "externalIds": {"DOI": "10.1000/s2.1"},
                "url": "https://www.semanticscholar.org/paper/s2-1",
                "citationCount": 14,
            },
            {
                "paperId": "s2-2",
                "title": "Clinical NLP Year Only Paper",
                "abstract": "Abstract 2",
                "authors": [{"name": "Carol Researcher"}],
                "year": 2023,
                "publicationDate": None,
                "externalIds": {},
                "url": "https://www.semanticscholar.org/paper/s2-2",
                "citationCount": 4,
            },
        ]
    }

    async def fake_s2_get(self, url, params=None, headers=None, **kwargs):
        return httpx.Response(
            200,
            json=sample_s2_json,
            request=httpx.Request("GET", url),
        )

    with patch.object(httpx.AsyncClient, "get", new=fake_s2_get):
        s2_papers, err = await search_semantic_scholar("clinical nlp", max_results=5)
        assert err is None
        assert len(s2_papers) == 2
        assert s2_papers[0]["publication_date"] == "2024-06-03"
        assert s2_papers[0]["publication_year"] == 2024
        # Year-only paper must NOT fabricate a month/day
        assert s2_papers[1]["publication_date"] is None
        assert s2_papers[1]["publication_year"] == 2023

    print("[PASS] arXiv & Semantic Scholar publication date extraction (no fabricated month/day)")


async def test_ist_serialization_and_paper_sorting():
    init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        reg = await client.post(
            "/api/auth/register",
            json={
                "full_name": "IST Tester",
                "email": "ist@example.edu",
                "password": "password123",
            },
        )
        assert reg.status_code == 201
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        user_id = reg.json()["user"]["id"]

        proj = await client.post(
            "/api/projects",
            headers=headers,
            json={
                "title": "IST & Sorting Test Project",
                "topic": "Medical AI",
                "domain": "Healthcare",
            },
        )
        assert proj.status_code == 201
        project_id = proj.json()["id"]

        # 1. Upload a PDF and verify timezone-aware UTC created_at serialization
        up = await client.post(
            "/api/summarization/upload",
            headers=headers,
            data={"project_id": str(project_id)},
            files={"file": ("new_upload.pdf", _create_pdf_bytes(), "application/pdf")},
        )
        assert up.status_code == 201
        uploaded_doc = up.json()
        assert uploaded_doc["created_at"].endswith(("Z", "+00:00"))

        # 2. Simulate an existing PDF stored with a naive UTC datetime (2026-12-08 04:00:00 UTC)
        db = SessionLocal()
        try:
            legacy_doc = UploadedDocument(
                project_id=project_id,
                user_id=user_id,
                filename="legacy_uuid.pdf",
                original_filename="legacy_paper.pdf",
                file_path="/tmp/legacy_uuid.pdf",
                file_size=2048,
                page_count=3,
                extracted_text="Legacy extracted text",
                chunks_json=[],
                created_at=datetime(2026, 12, 8, 4, 0, 0),
            )
            db.add(legacy_doc)
            db.commit()
            db.refresh(legacy_doc)
            legacy_id = legacy_doc.id
        finally:
            db.close()

        docs_res = await client.get(f"/api/summarization/documents/{project_id}", headers=headers)
        assert docs_res.status_code == 200
        legacy_out = next(d for d in docs_res.data if False) if False else next(
            d for d in docs_res.json() if d["id"] == legacy_id
        )
        # Naive DB timestamp 04:00:00 is serialized as explicit UTC (Z or +00:00) for frontend IST display (09:30 AM IST)
        assert legacy_out["created_at"] in (
            "2026-12-08T04:00:00Z",
            "2026-12-08T04:00:00+00:00",
        ), legacy_out["created_at"]
        print("[PASS] New & legacy uploaded PDF timestamps serialized as explicit UTC without altering DB")

        # 3. Insert combined arXiv, Semantic Scholar, year-only, and undated papers
        db = SessionLocal()
        try:
            db.add_all(
                [
                    ResearchPaper(
                        project_id=project_id,
                        user_id=user_id,
                        title="Newest arXiv Paper",
                        source="arxiv",
                        publication_date="2025-11-15",
                        publication_year=2025,
                    ),
                    ResearchPaper(
                        project_id=project_id,
                        user_id=user_id,
                        title="Mid Semantic Scholar Paper",
                        source="semantic_scholar",
                        publication_date="2024-06-03",
                        publication_year=2024,
                    ),
                    ResearchPaper(
                        project_id=project_id,
                        user_id=user_id,
                        title="Year Only Semantic Scholar Paper",
                        source="semantic_scholar",
                        publication_date=None,
                        publication_year=2024,
                    ),
                    ResearchPaper(
                        project_id=project_id,
                        user_id=user_id,
                        title="Oldest arXiv Paper",
                        source="arxiv",
                        publication_date="2023-01-20",
                        publication_year=2023,
                    ),
                    ResearchPaper(
                        project_id=project_id,
                        user_id=user_id,
                        title="Undated Paper",
                        source="semantic_scholar",
                        publication_date=None,
                        publication_year=None,
                    ),
                ]
            )
            db.commit()
        finally:
            db.close()

        newest_res = await client.get(
            f"/api/literature/{project_id}?sort_by=newest", headers=headers
        )
        assert newest_res.status_code == 200
        # Filter out the uploaded PDF companion paper so we check the 5 discovery papers
        newest_titles = [
            p["title"]
            for p in newest_res.json()
            if p["source"] in ("arxiv", "semantic_scholar")
        ]
        assert newest_titles == [
            "Newest arXiv Paper",
            "Mid Semantic Scholar Paper",
            "Year Only Semantic Scholar Paper",
            "Oldest arXiv Paper",
            "Undated Paper",
        ], newest_titles

        oldest_res = await client.get(
            f"/api/literature/{project_id}?sort_by=oldest", headers=headers
        )
        assert oldest_res.status_code == 200
        oldest_titles = [
            p["title"]
            for p in oldest_res.json()
            if p["source"] in ("arxiv", "semantic_scholar")
        ]
        assert oldest_titles == [
            "Oldest arXiv Paper",
            "Year Only Semantic Scholar Paper",
            "Mid Semantic Scholar Paper",
            "Newest arXiv Paper",
            "Undated Paper",
        ], oldest_titles
        print("[PASS] Combined arXiv & Semantic Scholar sorting (newest/oldest & undated last)")

        # 4. Verify summarization reuse by paper_id (does not invoke LLM when summary exists)
        db = SessionLocal()
        try:
            newest_paper = (
                db.query(ResearchPaper)
                .filter(
                    ResearchPaper.project_id == project_id,
                    ResearchPaper.title == "Newest arXiv Paper",
                )
                .first()
            )
            year_only_paper = (
                db.query(ResearchPaper)
                .filter(
                    ResearchPaper.project_id == project_id,
                    ResearchPaper.title == "Year Only Semantic Scholar Paper",
                )
                .first()
            )
            undated_paper = (
                db.query(ResearchPaper)
                .filter(
                    ResearchPaper.project_id == project_id,
                    ResearchPaper.title == "Undated Paper",
                )
                .first()
            )
            newest_paper.authors = ["Dr. A. One", "Dr. B. Two"]
            newest_id = newest_paper.id
            year_only_id = year_only_paper.id
            undated_id = undated_paper.id

            existing_summary = PaperSummary(
                project_id=project_id,
                user_id=user_id,
                paper_id=newest_id,
                title=newest_paper.title,
                research_objective="Cached objective for Newest arXiv Paper",
                problem_statement="Cached problem",
                methodology="Cached methodology",
                dataset="Cached dataset",
                algorithms="Cached algorithms",
                key_findings="Cached findings",
                results="Cached results",
                limitations="Cached limitations",
                conclusion="Cached conclusion",
                raw_structured_json={},
            )
            db.add(existing_summary)
            db.commit()
            db.refresh(existing_summary)
            existing_sum_id = existing_summary.id
        finally:
            db.close()

        # Call summarize for newest_id with summarize_text patched to raise if called
        with patch(
            "app.agents.summarization_agent.summarization_agent.summarize_text",
            side_effect=AssertionError("Should reuse existing summary instead of calling LLM"),
        ):
            reuse_res = await client.post(
                "/api/summarization/summarize",
                headers=headers,
                json={"project_id": project_id, "paper_id": newest_id},
            )
            assert reuse_res.status_code == 200, reuse_res.text
            assert reuse_res.json()["id"] == existing_sum_id
            assert reuse_res.json()["paper_id"] == newest_id
        print("[PASS] Summary reuse by paper_id skips unnecessary LLM calls")

        # 5. Verify /api/papers/compare preserves DB publication dates, authors, and key_findings
        async def fake_compare_json(*args, **kwargs):
            return {
                "papers": [
                    {
                        "paper_id": newest_id,
                        "title": "LLM Altered Title Ignored",
                        "research_objective": "Obj 1",
                        "problem_statement": "Prob 1",
                        "methodology": "Meth 1",
                        "dataset": "Data 1",
                        "algorithms": "Algo 1",
                        "key_findings": "Cached findings",
                        "results": "Res 1",
                        "limitations": "Lim 1",
                        "future_scope": "Fut 1",
                    },
                    {
                        "paper_id": year_only_id,
                        "title": "Year Only",
                        "research_objective": "Obj 2",
                        "problem_statement": "Prob 2",
                        "methodology": "Meth 2",
                        "dataset": "Data 2",
                        "algorithms": "Algo 2",
                        "key_findings": "Findings 2",
                        "results": "Res 2",
                        "limitations": "Lim 2",
                        "future_scope": "Fut 2",
                    },
                    {
                        "paper_id": undated_id,
                        "title": "Undated",
                        "research_objective": "Obj 3",
                        "problem_statement": "Prob 3",
                        "methodology": "Meth 3",
                        "dataset": "Data 3",
                        "algorithms": "Algo 3",
                        "key_findings": "Findings 3",
                        "results": "Res 3",
                        "limitations": "Lim 3",
                        "future_scope": "Fut 3",
                    },
                ],
                "synthesis": "Comparison synthesis",
            }

        with (
            patch("app.services.groq_service.groq_service.ensure_configured", return_value="gsk_mock"),
            patch("app.services.groq_service.groq_service.chat_json", side_effect=fake_compare_json),
        ):
            cmp_res = await client.post(
                "/api/papers/compare",
                headers=headers,
                json={
                    "project_id": project_id,
                    "paper_ids": [newest_id, year_only_id, undated_id],
                },
            )
        assert cmp_res.status_code == 200, cmp_res.text
        cmp_papers = cmp_res.json()["papers"]
        assert len(cmp_papers) == 3
        assert cmp_papers[0]["title"] == "Newest arXiv Paper"
        assert cmp_papers[0]["authors"] == ["Dr. A. One", "Dr. B. Two"]
        assert cmp_papers[0]["publication_date"] == "2025-11-15"
        assert cmp_papers[1]["publication_date"] is None
        assert cmp_papers[1]["publication_year"] == 2024
        assert cmp_papers[2]["publication_date"] is None
        assert cmp_papers[2]["publication_year"] is None
        print("[PASS] Paper comparison preserves exact DB publication dates & authors")

        # Cleanup
        await client.delete(f"/api/summarization/documents/{uploaded_doc['id']}", headers=headers)
        await client.delete(f"/api/projects/{project_id}", headers=headers)

    engine.dispose()
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(TEMP_DB_PATH + suffix)
        except OSError:
            pass


async def main():
    await test_api_parsing()
    await test_ist_serialization_and_paper_sorting()
    print("\nALL TIMESTAMP & PUBLICATION SORT BACKEND TESTS PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
