import asyncio
import json
import os
import sys
import tempfile
from unittest.mock import AsyncMock, patch

TEMP_DB_FD, TEMP_DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(TEMP_DB_FD)
os.environ["DATABASE_URL"] = f"sqlite:///{TEMP_DB_PATH.replace(os.sep, '/')}"
os.environ["SECRET_KEY"] = "test-secret-key-supervisor"
os.environ["GROQ_API_KEY"] = "gsk_test_mock_key_for_unit_verification"

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.agents.supervisor_agent import supervisor_agent
from app.core.security import hash_password
from app.database.session import SessionLocal, engine, init_db
from app.models.models import (
    AgentExecutionLog,
    Citation,
    GeneratedReport,
    MethodologyRecommendation,
    PaperSummary,
    ResearchGap,
    ResearchPaper,
    ResearchProject,
    ResearchSession,
    User,
)


async def fake_chat_json(system_prompt: str, user_prompt: str, **kwargs):
    sp = system_prompt.lower()
    if "supervisor agent" in sp:
        return {
            "refined_objective": "Investigate generative AI applications in clinical workflows.",
            "search_queries": ["generative AI healthcare"],
            "focus_aspects": ["clinical safety", "EHR summarization"],
            "plan": supervisor_agent.DEFAULT_PLAN,
        }
    if "literature discovery" in sp:
        if "score each paper" in user_prompt.lower():
            return {"scores": [{"idx": 0, "score": 0.95}, {"idx": 1, "score": 0.91}]}
        return {"primary_query": "generative AI healthcare", "secondary_query": "clinical LLM"}
    if "paper summarization" in sp:
        return {
            "research_objective": "Evaluate LLMs in clinical triage.",
            "problem_statement": "High clinician documentation burden.",
            "methodology": "Retrospective benchmark evaluation.",
            "dataset": "MIMIC-IV clinical notes.",
            "algorithms": "Transformer-based LLMs.",
            "key_findings": "Improved summarization speed.",
            "results": "87% clinician preference.",
            "limitations": "Hallucination risk in edge cases.",
            "conclusion": "Requires human-in-the-loop verification.",
        }
    if "research gap" in sp:
        return {
            "gaps": [
                {
                    "gap_title": "Prospective Multi-Site Validation Gap",
                    "description": "Within the analyzed papers, evaluations rely primarily on retrospective datasets.",
                    "why_it_matters": "Clinical deployment requires prospective safety evidence.",
                    "supporting_papers": ["Clinical GenAI Survey"],
                    "future_directions": ["Run prospective multi-hospital trials"],
                    "research_questions": ["RQ1: How do clinical LLMs perform prospectively?"],
                }
            ]
        }
    if "methodology recommendation" in sp:
        return {
            "recommended_methodology": "Prospective Mixed-Method Clinical Validation",
            "approach_type": "Mixed-Method",
            "research_design": "Two-phase shadow deployment followed by clinician audit.",
            "data_collection_approach": "De-identified EHR encounters across two sites.",
            "suggested_datasets": ["MIMIC-IV", "MedQA"],
            "algorithms_and_models": ["Retrieval-Augmented Clinical LLM"],
            "tools_and_technologies": ["FastAPI", "PyMuPDF"],
            "evaluation_metrics": ["F1-score", "Clinician Safety Rating"],
            "expected_challenges": ["Patient privacy compliance"],
            "rationale": "AI recommendation directly addressing retrospective bias.",
        }
    if "report generation" in sp:
        return {
            "title": "Generative AI in Healthcare: Comprehensive Analysis",
            "abstract": "Synthesized multi-agent academic report.",
            "introduction": "Generative AI is transforming clinical NLP.",
            "problem_statement": "Need safe and verifiable clinical integration.",
            "research_objectives": "1. Survey literature. 2. Identify gaps.",
            "literature_review": "Reviewed recent clinical LLM papers.",
            "comparative_analysis": "Compared datasets and limitations.",
            "identified_research_gaps": "Potential gap in prospective validation.",
            "proposed_methodology": "[AI-Recommended] Prospective mixed-method validation.",
            "expected_outcomes": "[AI-Projected] Safer human-in-the-loop workflows.",
            "limitations": "Based on sampled open-access literature.",
            "conclusion": "Human oversight remains essential.",
            "references": "[1] Smith, A. (2024).",
        }
    return {}


async def fake_search_papers(query: str, keywords=None, sources=None, max_results=10):
    return {
        "papers": [
            {
                "title": "Clinical GenAI Survey",
                "authors": ["Alice Smith", "Bob Jones"],
                "abstract": "Survey of generative AI in healthcare.",
                "publication_year": 2024,
                "publication_date": "2024-05-10",
                "doi": "10.1000/genai.2024.1",
                "arxiv_id": "2405.00001",
                "semantic_scholar_id": None,
                "url": "https://arxiv.org/abs/2405.00001",
                "source": "arxiv",
                "relevance_score": 0.92,
                "citation_count": 12,
            },
            {
                "title": "Safety Benchmarks for Medical LLMs",
                "authors": ["Carol Lee"],
                "abstract": "Evaluating clinical LLM hallucination rates.",
                "publication_year": 2024,
                "publication_date": "2024-07-01",
                "doi": "10.1000/genai.2024.2",
                "arxiv_id": None,
                "semantic_scholar_id": "s2_123",
                "url": "https://doi.org/10.1000/genai.2024.2",
                "source": "semantic_scholar",
                "relevance_score": 0.88,
                "citation_count": 8,
            },
        ],
        "errors": {},
        "query_used": query,
    }


async def main():
    init_db()
    db = SessionLocal()
    try:
        user = User(
            full_name="Supervisor Tester",
            email="sup@example.edu",
            hashed_password=hash_password("password123"),
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        project = ResearchProject(
            user_id=user.id,
            title="Healthcare GenAI",
            topic="Generative AI in Healthcare",
            objectives="Analyze literature and propose methodology",
            keywords=["generative AI", "healthcare"],
            domain="Healthcare & Biomedical Sciences",
        )
        db.add(project)
        db.commit()
        db.refresh(project)

        session = supervisor_agent.initialize_session(
            db=db,
            project=project,
            user_id=user.id,
            query="Research the applications of Generative AI in healthcare",
        )
        session_id = session.id
        project_id = project.id
    finally:
        db.close()

    with (
        patch("app.services.groq_service.groq_service.chat_json", side_effect=fake_chat_json),
        patch("app.agents.literature_agent.search_academic_papers", side_effect=fake_search_papers),
    ):
        await supervisor_agent.execute_session(session_id, max_papers=5)

    db = SessionLocal()
    try:
        sess = db.query(ResearchSession).filter(ResearchSession.id == session_id).first()
        assert sess.status == "completed", f"Expected completed, got {sess.status}: {sess.error_message}"
        logs = (
            db.query(AgentExecutionLog)
            .filter(AgentExecutionLog.session_id == session_id)
            .order_by(AgentExecutionLog.step_number.asc())
            .all()
        )
        assert len(logs) == 8
        assert all(l.status == "completed" for l in logs), [(l.step_number, l.status, l.error_message) for l in logs]
        assert db.query(ResearchPaper).filter(ResearchPaper.project_id == project_id).count() == 2
        assert db.query(PaperSummary).filter(PaperSummary.project_id == project_id).count() == 2
        assert db.query(ResearchGap).filter(ResearchGap.project_id == project_id).count() == 1
        assert db.query(Citation).filter(Citation.project_id == project_id).count() == 2
        assert db.query(MethodologyRecommendation).filter(MethodologyRecommendation.project_id == project_id).count() == 1
        assert db.query(GeneratedReport).filter(GeneratedReport.project_id == project_id).count() == 1
        assert sess.shared_state["validation"]["all_checks_passed"] is True
        print("[PASS] Supervisor Agent full 8-step multi-agent workflow & parallel execution verified!")
    finally:
        db.close()
        engine.dispose()
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(TEMP_DB_PATH + suffix)
            except OSError:
                pass


if __name__ == "__main__":
    asyncio.run(main())
