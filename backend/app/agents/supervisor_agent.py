import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.agents.citation_agent import citation_agent
from app.agents.literature_agent import literature_agent
from app.agents.methodology_agent import methodology_agent
from app.agents.report_agent import report_agent
from app.agents.research_gap_agent import research_gap_agent
from app.agents.summarization_agent import summarization_agent
from app.core.config import get_settings
from app.database.session import SessionLocal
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
)
from app.services.groq_service import GroqConfigError, GroqRateLimitError, groq_service


def _utcnow():
    return datetime.now(timezone.utc)


class SupervisorAgent:
    """
    Central orchestrator of ResearchPilot.
    Decomposes a user's research query into an execution plan, delegates to
    specialized agents, executes independent stages in parallel, maintains shared
    research state, tracks per-agent logs & retries, and validates final completeness.
    """

    SYSTEM_PROMPT = (
        "You are the Supervisor Agent of ResearchPilot, an academic multi-agent research system.\n"
        "Analyze the user's research query and project context, decompose it into concrete sub-tasks "
        "for specialized agents (Literature Discovery, Paper Summarization, Research Gap Identification, "
        "Methodology Recommendation, Citation Management, Report Generation), and define key focus areas."
    )

    DEFAULT_PLAN = [
        {"step": 1, "agent": "Supervisor Agent", "task": "Understand research objective & decompose workflow"},
        {"step": 2, "agent": "Literature Discovery Agent", "task": "Search arXiv & Semantic Scholar for relevant papers"},
        {"step": 3, "agent": "Paper Summarization Agent", "task": "Summarize discovered papers into structured sections"},
        {"step": 4, "agent": "Research Gap Identification Agent", "task": "Analyze summaries to identify potential research gaps"},
        {"step": 5, "agent": "Citation Management Agent", "task": "Format and verify IEEE, APA, MLA & BibTeX citations"},
        {"step": 6, "agent": "Methodology Recommendation Agent", "task": "Recommend methodology, datasets, models & metrics"},
        {"step": 7, "agent": "Report Generation Agent", "task": "Synthesize 13-section academic research report"},
        {"step": 8, "agent": "Supervisor Agent", "task": "Validate completeness and finalize shared research state"},
    ]

    async def create_execution_plan(
        self, query: str, project: ResearchProject
    ) -> Dict[str, Any]:
        groq_service.ensure_configured()
        prompt = (
            f"Project Title: {project.title}\n"
            f"Domain: {project.domain}\n"
            f"Project Objectives: {project.objectives}\n"
            f"Keywords: {project.keywords}\n"
            f"User Query: {query}\n\n"
            "Decompose this research request into an execution plan and refined academic sub-queries.\n"
            "Return JSON:\n"
            "{\n"
            '  "refined_objective": "Clear academic objective statement",\n'
            '  "search_queries": ["primary search phrase", "secondary search phrase"],\n'
            '  "focus_aspects": ["aspect 1", "aspect 2", "aspect 3"],\n'
            '  "plan": [\n'
            '    {"step": 1, "agent": "Supervisor Agent", "task": "..."},\n'
            '    {"step": 2, "agent": "Literature Discovery Agent", "task": "..."},\n'
            '    {"step": 3, "agent": "Paper Summarization Agent", "task": "..."},\n'
            '    {"step": 4, "agent": "Research Gap Identification Agent", "task": "..."},\n'
            '    {"step": 5, "agent": "Citation Management Agent", "task": "..."},\n'
            '    {"step": 6, "agent": "Methodology Recommendation Agent", "task": "..."},\n'
            '    {"step": 7, "agent": "Report Generation Agent", "task": "..."},\n'
            '    {"step": 8, "agent": "Supervisor Agent", "task": "Validate completeness & assemble final output"}\n'
            "  ]\n"
            "}"
        )
        try:
            plan_data = await groq_service.chat_json(
                system_prompt=self.SYSTEM_PROMPT,
                user_prompt=prompt,
                model=get_settings().GROQ_FAST_MODEL,
                temperature=0.15,
                max_tokens=1200,
            )
            plan = plan_data.get("plan")
            if not isinstance(plan, list) or len(plan) < 6:
                plan = self.DEFAULT_PLAN
            return {
                "refined_objective": plan_data.get("refined_objective") or query,
                "search_queries": plan_data.get("search_queries") or [query],
                "focus_aspects": plan_data.get("focus_aspects") or [],
                "plan": plan,
            }
        except GroqConfigError:
            raise
        except Exception:
            return {
                "refined_objective": query,
                "search_queries": [query],
                "focus_aspects": [],
                "plan": self.DEFAULT_PLAN,
            }

    def initialize_session(
        self,
        db: Session,
        project: ResearchProject,
        user_id: int,
        query: str,
    ) -> ResearchSession:
        session = ResearchSession(
            project_id=project.id,
            user_id=user_id,
            query=query,
            status="pending",
            execution_plan=self.DEFAULT_PLAN,
            shared_state={
                "query": query,
                "project_title": project.title,
                "domain": project.domain,
                "paper_ids": [],
                "summary_ids": [],
                "gap_ids": [],
                "citation_ids": [],
                "methodology_id": None,
                "report_id": None,
                "validation": {},
            },
            current_step="Queued for Supervisor Agent",
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        for item in self.DEFAULT_PLAN:
            log = AgentExecutionLog(
                session_id=session.id,
                user_id=user_id,
                agent_name=item["agent"],
                step_number=item["step"],
                task_description=item["task"],
                status="pending",
            )
            db.add(log)
        db.commit()
        db.refresh(session)
        return session

    def _update_log(
        self,
        db: Session,
        session_id: int,
        step_number: int,
        status: str,
        input_summary: str = "",
        output_summary: str = "",
        error_message: Optional[str] = None,
        attempt_delta: int = 0,
        duration_ms: Optional[int] = None,
    ):
        log = (
            db.query(AgentExecutionLog)
            .filter(
                AgentExecutionLog.session_id == session_id,
                AgentExecutionLog.step_number == step_number,
            )
            .first()
        )
        if not log:
            return
        log.status = status
        if attempt_delta:
            log.attempt_count = (log.attempt_count or 0) + attempt_delta
        if status == "running" and not log.started_at:
            log.started_at = _utcnow()
        if status in ("completed", "failed"):
            log.completed_at = _utcnow()
        if input_summary:
            log.input_summary = input_summary[:1000]
        if output_summary:
            log.output_summary = output_summary[:1000]
        if error_message is not None:
            log.error_message = error_message[:1500]
        if duration_ms is not None:
            log.duration_ms = duration_ms
        db.commit()

    async def _run_with_retry(self, coro_factory, retries: int = 2):
        last_exc = None
        for attempt in range(1, retries + 2):
            try:
                return await coro_factory(), attempt
            except (GroqConfigError, GroqRateLimitError):
                # Do not immediately retry rate-limit errors after GroqService exhausted its cooldown retries.
                raise
            except Exception as exc:
                last_exc = exc
                if attempt <= retries:
                    await asyncio.sleep(1.5 * attempt)
        raise last_exc

    async def execute_session(
        self,
        session_id: int,
        max_papers: int = 8,
        include_sources: Optional[List[str]] = None,
    ):
        db = SessionLocal()
        try:
            session = db.query(ResearchSession).filter(ResearchSession.id == session_id).first()
            if not session:
                return
            project = db.query(ResearchProject).filter(ResearchProject.id == session.project_id).first()
            if not project:
                session.status = "failed"
                session.error_message = "Associated project not found."
                db.commit()
                return

            session.status = "running"
            session.started_at = _utcnow()
            session.error_message = None
            session.current_step = "Step 1: Supervisor analyzing objective & planning"
            db.commit()

            # Ensure Groq is configured before starting multi-agent execution
            groq_service.ensure_configured()

            # --- STEP 1: Supervisor Planning ---
            t0 = time.monotonic()
            self._update_log(
                db, session_id, 1, "running",
                input_summary=f"Query: {session.query}",
                attempt_delta=1,
            )
            try:
                plan_result = await self.create_execution_plan(session.query, project)
                session.execution_plan = plan_result["plan"]
                state = dict(session.shared_state or {})
                state["refined_objective"] = plan_result["refined_objective"]
                state["focus_aspects"] = plan_result["focus_aspects"]
                session.shared_state = state
                db.commit()
                self._update_log(
                    db, session_id, 1, "completed",
                    output_summary=f"Objective: {plan_result['refined_objective'][:250]}",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            except Exception as exc:
                self._update_log(db, session_id, 1, "failed", error_message=str(exc))
                raise

            # --- STEP 2: Literature Discovery ---
            t0 = time.monotonic()
            session.current_step = "Step 2: Literature Discovery Agent searching arXiv & Semantic Scholar"
            db.commit()
            self._update_log(
                db, session_id, 2, "running",
                input_summary=f"Searching for: {session.query}",
                attempt_delta=1,
            )
            discovered_papers_models: List[ResearchPaper] = []
            try:
                lit_res, attempts = await self._run_with_retry(
                    lambda: literature_agent.discover_papers(
                        query=session.query,
                        keywords=project.keywords,
                        sources=include_sources or ["arxiv", "semantic_scholar"],
                        max_results=max_papers,
                    )
                )
                raw_papers = lit_res.get("papers", [])
                if not raw_papers:
                    api_errs = lit_res.get("errors", {})
                    raise RuntimeError(
                        f"No papers returned from academic APIs. Details: {api_errs or 'Try broader keywords.'}"
                    )

                for p in raw_papers:
                    paper_model = ResearchPaper(
                        project_id=project.id,
                        user_id=session.user_id,
                        session_id=session.id,
                        title=p["title"][:600],
                        authors=p.get("authors", []),
                        abstract=p.get("abstract", ""),
                        publication_year=p.get("publication_year"),
                        publication_date=p.get("publication_date"),
                        doi=p.get("doi"),
                        arxiv_id=p.get("arxiv_id"),
                        semantic_scholar_id=p.get("semantic_scholar_id"),
                        url=p.get("url"),
                        source=p.get("source", "arxiv"),
                        relevance_score=p.get("relevance_score", 0.0),
                        citation_count=p.get("citation_count"),
                        is_saved=True,
                    )
                    db.add(paper_model)
                    discovered_papers_models.append(paper_model)
                db.commit()
                for pm in discovered_papers_models:
                    db.refresh(pm)

                state = dict(session.shared_state or {})
                state["paper_ids"] = [pm.id for pm in discovered_papers_models]
                state["literature_errors"] = lit_res.get("errors", {})
                session.shared_state = state
                db.commit()

                self._update_log(
                    db, session_id, 2, "completed",
                    output_summary=f"Discovered {len(discovered_papers_models)} unique papers.",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            except Exception as exc:
                self._update_log(db, session_id, 2, "failed", error_message=str(exc))
                raise

            # --- STEP 3: Paper Summarization (parallelized up to 5 top papers) ---
            t0 = time.monotonic()
            session.current_step = "Step 3: Paper Summarization Agent analyzing discovered papers"
            db.commit()
            papers_to_summarize = [p for p in discovered_papers_models if (p.abstract or "").strip()][:5]
            if not papers_to_summarize:
                papers_to_summarize = discovered_papers_models[:4]

            self._update_log(
                db, session_id, 3, "running",
                input_summary=f"Summarizing {len(papers_to_summarize)} top papers sequentially (rate-limit safe)",
                attempt_delta=1,
            )

            summary_models: List[PaperSummary] = []
            try:
                async def _summarize_one(paper_obj: ResearchPaper):
                    content = (
                        f"Title: {paper_obj.title}\n"
                        f"Authors: {', '.join(paper_obj.authors or [])}\n"
                        f"Year: {paper_obj.publication_year}\n"
                        f"Abstract: {paper_obj.abstract or 'No abstract available.'}"
                    )
                    structured = await summarization_agent.summarize_text(paper_obj.title, content)
                    return paper_obj, structured

                # Strict concurrency limit of 1 to stay within low Groq TPM limits (e.g., 8,000 TPM).
                sem = asyncio.Semaphore(1)

                async def _bounded_summarize(paper_obj: ResearchPaper):
                    async with sem:
                        return await _summarize_one(paper_obj)

                summary_results = await asyncio.gather(
                    *[_bounded_summarize(p) for p in papers_to_summarize],
                    return_exceptions=True,
                )

                # Keep the error for each failed paper instead of silently skipping it.
                summary_errors = []

                for paper_obj, res in zip(papers_to_summarize, summary_results):
                    if isinstance(res, BaseException):
                        error_detail = (
                            f"Paper: {paper_obj.title} | "
                            f"Error: {type(res).__name__}: {str(res)}"
                        )
                        summary_errors.append(error_detail)
                        print(f"[SUMMARIZATION ERROR] {error_detail}")
                        continue

                    _, sdata = res
                    sm = PaperSummary(
                        project_id=project.id,
                        user_id=session.user_id,
                        paper_id=paper_obj.id,
                        title=paper_obj.title,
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
                    db.add(sm)
                    summary_models.append(sm)

                if not summary_models:
                    details = "\n".join(summary_errors) or "No detailed error was returned."
                    raise RuntimeError(
                        "Paper Summarization Agent failed for all selected papers.\n"
                        f"Detailed errors:\n{details}"
                    )

                db.commit()
                for sm in summary_models:
                    db.refresh(sm)

                state = dict(session.shared_state or {})
                state["summary_ids"] = [sm.id for sm in summary_models]
                session.shared_state = state
                db.commit()

                self._update_log(
                    db, session_id, 3, "completed",
                    output_summary=f"Generated {len(summary_models)} structured paper summaries.",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            except Exception as exc:
                self._update_log(db, session_id, 3, "failed", error_message=str(exc))
                raise

            # --- STEPS 4 & 5 IN PARALLEL: Research Gap Identification & Citation Management ---
            session.current_step = "Steps 4 & 5: Research Gap Agent & Citation Agent running in parallel"
            db.commit()
            self._update_log(
                db, session_id, 4, "running",
                input_summary=f"Analyzing {len(summary_models)} paper summaries for potential gaps",
                attempt_delta=1,
            )
            self._update_log(
                db, session_id, 5, "running",
                input_summary=f"Formatting IEEE, APA, MLA, BibTeX for {len(discovered_papers_models)} papers",
                attempt_delta=1,
            )

            summaries_dicts = [
                {
                    "title": sm.title,
                    "research_objective": sm.research_objective,
                    "methodology": sm.methodology,
                    "dataset": sm.dataset,
                    "results": sm.results,
                    "limitations": sm.limitations,
                }
                for sm in summary_models
            ]
            papers_dicts = [
                {
                    "id": pm.id,
                    "title": pm.title,
                    "authors": pm.authors,
                    "publication_year": pm.publication_year,
                    "doi": pm.doi,
                    "arxiv_id": pm.arxiv_id,
                    "url": pm.url,
                    "source": pm.source,
                }
                for pm in discovered_papers_models
            ]

            t_parallel = time.monotonic()
            gaps_task = self._run_with_retry(
                lambda: research_gap_agent.identify_gaps(session.query, summaries_dicts)
            )
            cites_task = citation_agent.generate_and_verify(papers_dicts)

            gaps_outcome, cites_outcome = await asyncio.gather(
                gaps_task, cites_task, return_exceptions=True
            )

            gap_models: List[ResearchGap] = []
            if isinstance(gaps_outcome, Exception):
                self._update_log(db, session_id, 4, "failed", error_message=str(gaps_outcome))
                raise gaps_outcome
            else:
                raw_gaps, _ = gaps_outcome
                for g in raw_gaps:
                    gm = ResearchGap(
                        project_id=project.id,
                        user_id=session.user_id,
                        session_id=session.id,
                        gap_title=g["gap_title"][:400],
                        description=g["description"],
                        why_it_matters=g["why_it_matters"],
                        supporting_papers=g["supporting_papers"],
                        future_directions=g["future_directions"],
                        research_questions=g["research_questions"],
                    )
                    db.add(gm)
                    gap_models.append(gm)
                db.commit()
                for gm in gap_models:
                    db.refresh(gm)
                self._update_log(
                    db, session_id, 4, "completed",
                    output_summary=f"Identified {len(gap_models)} potential research gaps.",
                    duration_ms=int((time.monotonic() - t_parallel) * 1000),
                )

            citation_models: List[Citation] = []
            if isinstance(cites_outcome, Exception):
                self._update_log(db, session_id, 5, "failed", error_message=str(cites_outcome))
            else:
                for c in cites_outcome.get("citations", []):
                    cm = Citation(
                        project_id=project.id,
                        user_id=session.user_id,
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
                    db.add(cm)
                    citation_models.append(cm)
                db.commit()
                for cm in citation_models:
                    db.refresh(cm)
                self._update_log(
                    db, session_id, 5, "completed",
                    output_summary=f"Formatted {len(citation_models)} verified bibliographic citations.",
                    duration_ms=int((time.monotonic() - t_parallel) * 1000),
                )

            state = dict(session.shared_state or {})
            state["gap_ids"] = [gm.id for gm in gap_models]
            state["citation_ids"] = [cm.id for cm in citation_models]
            session.shared_state = state
            db.commit()

            # --- STEP 6: Methodology Recommendation ---
            t0 = time.monotonic()
            session.current_step = "Step 6: Methodology Agent designing research approach"
            db.commit()
            self._update_log(
                db, session_id, 6, "running",
                input_summary=f"Recommending methodology for {len(gap_models)} potential gaps",
                attempt_delta=1,
            )
            gaps_dicts = [
                {
                    "gap_title": gm.gap_title,
                    "description": gm.description,
                    "why_it_matters": gm.why_it_matters,
                    "supporting_papers": gm.supporting_papers,
                    "future_directions": gm.future_directions,
                    "research_questions": gm.research_questions,
                }
                for gm in gap_models
            ]
            try:
                meth_data, _ = await self._run_with_retry(
                    lambda: methodology_agent.recommend_methodology(
                        topic=session.query,
                        domain=project.domain,
                        gaps=gaps_dicts,
                    )
                )
                meth_model = MethodologyRecommendation(
                    project_id=project.id,
                    user_id=session.user_id,
                    session_id=session.id,
                    recommended_methodology=meth_data["recommended_methodology"][:300],
                    approach_type=meth_data["approach_type"][:100],
                    research_design=meth_data["research_design"],
                    data_collection_approach=meth_data["data_collection_approach"],
                    suggested_datasets=meth_data["suggested_datasets"],
                    algorithms_and_models=meth_data["algorithms_and_models"],
                    tools_and_technologies=meth_data["tools_and_technologies"],
                    evaluation_metrics=meth_data["evaluation_metrics"],
                    expected_challenges=meth_data["expected_challenges"],
                    rationale=meth_data["rationale"],
                )
                db.add(meth_model)
                db.commit()
                db.refresh(meth_model)

                state = dict(session.shared_state or {})
                state["methodology_id"] = meth_model.id
                session.shared_state = state
                db.commit()

                self._update_log(
                    db, session_id, 6, "completed",
                    output_summary=f"Recommended {meth_model.approach_type}: {meth_model.recommended_methodology}",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            except Exception as exc:
                self._update_log(db, session_id, 6, "failed", error_message=str(exc))
                raise

            # --- STEP 7: Report Generation ---
            t0 = time.monotonic()
            session.current_step = "Step 7: Report Generation Agent synthesizing 13-section report"
            db.commit()
            self._update_log(
                db, session_id, 7, "running",
                input_summary="Combining summaries, gaps, methodology, and citations into full report",
                attempt_delta=1,
            )
            cites_dicts = [
                {
                    "paper_title": cm.paper_title,
                    "ieee_text": cm.ieee_text,
                    "apa_text": cm.apa_text,
                }
                for cm in citation_models
            ]
            try:
                sections, _ = await self._run_with_retry(
                    lambda: report_agent.generate_report(
                        project_title=project.title,
                        topic=session.query,
                        objectives=project.objectives or state.get("refined_objective", ""),
                        domain=project.domain,
                        summaries=summaries_dicts,
                        gaps=gaps_dicts,
                        methodology=meth_data,
                        citations=cites_dicts,
                    )
                )
                report_model = GeneratedReport(
                    project_id=project.id,
                    user_id=session.user_id,
                    session_id=session.id,
                    title=sections.get("title") or f"Research Report: {project.title}",
                    sections_json=sections,
                )
                db.add(report_model)
                db.commit()
                db.refresh(report_model)

                state = dict(session.shared_state or {})
                state["report_id"] = report_model.id
                session.shared_state = state
                db.commit()

                self._update_log(
                    db, session_id, 7, "completed",
                    output_summary=f"Generated 13-section report: '{report_model.title}'",
                    duration_ms=int((time.monotonic() - t0) * 1000),
                )
            except Exception as exc:
                self._update_log(db, session_id, 7, "failed", error_message=str(exc))
                raise

            # --- STEP 8: Supervisor Validation & Finalization ---
            t0 = time.monotonic()
            session.current_step = "Step 8: Supervisor Agent validating completeness"
            db.commit()
            self._update_log(
                db, session_id, 8, "running",
                input_summary="Validating outputs across all 6 specialized agents",
                attempt_delta=1,
            )
            validation = {
                "papers_discovered": len(discovered_papers_models),
                "papers_summarized": len(summary_models),
                "gaps_identified": len(gap_models),
                "citations_generated": len(citation_models),
                "methodology_generated": bool(meth_model.id),
                "report_sections_present": sum(
                    1 for k in report_agent.SECTION_KEYS if (sections.get(k) or "").strip()
                ),
                "all_checks_passed": (
                    len(discovered_papers_models) > 0
                    and len(summary_models) > 0
                    and len(gap_models) > 0
                    and bool(meth_model.id)
                    and bool(report_model.id)
                ),
            }
            state = dict(session.shared_state or {})
            state["validation"] = validation
            session.shared_state = state
            session.status = "completed"
            session.current_step = "Completed"
            session.completed_at = _utcnow()
            db.commit()

            self._update_log(
                db, session_id, 8, "completed",
                output_summary=(
                    f"Validated: {validation['papers_discovered']} papers, "
                    f"{validation['papers_summarized']} summaries, "
                    f"{validation['gaps_identified']} gaps, "
                    f"{validation['report_sections_present']}/13 report sections."
                ),
                duration_ms=int((time.monotonic() - t0) * 1000),
            )

        except Exception as exc:
            session = db.query(ResearchSession).filter(ResearchSession.id == session_id).first()
            if session:
                session.status = "failed"
                session.error_message = str(exc)
                session.current_step = "Failed"
                session.completed_at = _utcnow()
                db.commit()
        finally:
            db.close()


supervisor_agent = SupervisorAgent()
