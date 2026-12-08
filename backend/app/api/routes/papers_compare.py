from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.projects import get_owned_project
from app.core.security import get_current_user
from app.database.session import get_db
from app.models.models import PaperSummary, ResearchPaper, User
from app.schemas.schemas import PaperCompareRequest
from app.services.groq_service import GroqAPIError, GroqConfigError, groq_service, wrap_untrusted_content

router = APIRouter(prefix="/api/papers", tags=["Paper Comparison"])


@router.post("/compare")
async def compare_papers(
    payload: PaperCompareRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dict[str, Any]:
    project = get_owned_project(db, payload.project_id, current_user.id)

    selected_items: List[Dict[str, Any]] = []
    metadata_by_paper_id: Dict[int, Dict[str, Any]] = {}
    seen_paper_ids = set()

    if payload.summary_ids:
        summaries = (
            db.query(PaperSummary)
            .filter(
                PaperSummary.project_id == project.id,
                PaperSummary.user_id == current_user.id,
                PaperSummary.id.in_(payload.summary_ids),
            )
            .all()
        )
        for s in summaries:
            paper_meta: Dict[str, Any] = {
                "paper_id": s.paper_id,
                "title": s.title,
                "authors": [],
                "publication_date": None,
                "publication_year": None,
                "source": None,
            }
            if s.paper_id:
                linked = (
                    db.query(ResearchPaper)
                    .filter(
                        ResearchPaper.id == s.paper_id,
                        ResearchPaper.user_id == current_user.id,
                    )
                    .first()
                )
                if linked:
                    paper_meta = {
                        "paper_id": linked.id,
                        "title": linked.title,
                        "authors": linked.authors or [],
                        "publication_date": linked.publication_date,
                        "publication_year": linked.publication_year,
                        "source": linked.source,
                    }
                    seen_paper_ids.add(linked.id)
                    metadata_by_paper_id[linked.id] = paper_meta

            selected_items.append(
                {
                    "paper_id": paper_meta["paper_id"],
                    "title": s.title,
                    "authors": paper_meta["authors"],
                    "publication_date": paper_meta["publication_date"],
                    "publication_year": paper_meta["publication_year"],
                    "research_objective": s.research_objective,
                    "problem_statement": s.problem_statement,
                    "methodology": s.methodology,
                    "dataset": s.dataset,
                    "algorithms": s.algorithms,
                    "key_findings": s.key_findings,
                    "results": s.results,
                    "limitations": s.limitations,
                    "conclusion": s.conclusion,
                }
            )

    if payload.paper_ids:
        papers = (
            db.query(ResearchPaper)
            .filter(
                ResearchPaper.project_id == project.id,
                ResearchPaper.user_id == current_user.id,
                ResearchPaper.id.in_(payload.paper_ids),
            )
            .all()
        )
        # Preserve caller's selected order
        paper_by_id = {p.id: p for p in papers}
        for pid in payload.paper_ids:
            p = paper_by_id.get(pid)
            if not p or p.id in seen_paper_ids:
                continue
            seen_paper_ids.add(p.id)
            paper_meta = {
                "paper_id": p.id,
                "title": p.title,
                "authors": p.authors or [],
                "publication_date": p.publication_date,
                "publication_year": p.publication_year,
                "source": p.source,
            }
            metadata_by_paper_id[p.id] = paper_meta

            existing_sum = (
                db.query(PaperSummary)
                .filter(
                    PaperSummary.paper_id == p.id,
                    PaperSummary.user_id == current_user.id,
                )
                .order_by(PaperSummary.created_at.desc(), PaperSummary.id.desc())
                .first()
            )
            if existing_sum:
                selected_items.append(
                    {
                        "paper_id": p.id,
                        "title": p.title,
                        "authors": p.authors or [],
                        "publication_date": p.publication_date,
                        "publication_year": p.publication_year,
                        "research_objective": existing_sum.research_objective,
                        "problem_statement": existing_sum.problem_statement,
                        "methodology": existing_sum.methodology,
                        "dataset": existing_sum.dataset,
                        "algorithms": existing_sum.algorithms,
                        "key_findings": existing_sum.key_findings,
                        "results": existing_sum.results,
                        "limitations": existing_sum.limitations,
                        "conclusion": existing_sum.conclusion,
                    }
                )
            else:
                selected_items.append(
                    {
                        "paper_id": p.id,
                        "title": p.title,
                        "publication_date": p.publication_date,
                        "publication_year": p.publication_year,
                        "authors": p.authors or [],
                        "abstract": p.abstract,
                    }
                )

    if len(selected_items) < 2:
        raise HTTPException(
            status_code=400,
            detail="Select at least 2 papers or paper summaries to compare.",
        )

    capped_items = selected_items[:5]
    prompt = (
        f"Papers to Compare:\n{wrap_untrusted_content('comparison_papers', str(capped_items))}\n\n"
        "Compare these papers strictly based on the provided information across all parameters. "
        "Keep the same paper_id for each entry. "
        "If a parameter is not mentioned in a paper's abstract/summary, state 'Not specified in source'.\n"
        "Return JSON:\n"
        "{\n"
        '  "papers": [\n'
        "    {\n"
        '      "paper_id": 1,\n'
        '      "title": "...",\n'
        '      "research_objective": "...",\n'
        '      "problem_statement": "...",\n'
        '      "methodology": "...",\n'
        '      "dataset": "...",\n'
        '      "algorithms": "...",\n'
        '      "key_findings": "...",\n'
        '      "results": "...",\n'
        '      "limitations": "...",\n'
        '      "future_scope": "..."\n'
        "    }\n"
        "  ],\n"
        '  "synthesis": "Concise comparative takeaway highlighting key contrasts and trade-offs."\n'
        "}"
    )

    try:
        result = await groq_service.chat_json(
            system_prompt=(
                "You are an academic comparative analysis specialist in ResearchPilot. "
                "Compare research papers objectively without inventing metrics, authors, or dates."
            ),
            user_prompt=prompt,
            temperature=0.15,
            max_tokens=3000,
        )
        raw_papers = result.get("papers", [])
        enriched_papers: List[Dict[str, Any]] = []

        for idx, entry in enumerate(raw_papers):
            if not isinstance(entry, dict):
                continue
            pid = entry.get("paper_id")
            meta = metadata_by_paper_id.get(pid) if pid in metadata_by_paper_id else None
            if meta is None and idx < len(capped_items):
                fallback_pid = capped_items[idx].get("paper_id")
                if fallback_pid in metadata_by_paper_id:
                    meta = metadata_by_paper_id[fallback_pid]
                else:
                    meta = capped_items[idx]

            enriched = dict(entry)
            if meta:
                enriched["paper_id"] = meta.get("paper_id")
                enriched["title"] = meta.get("title") or enriched.get("title")
                enriched["authors"] = meta.get("authors") or []
                enriched["publication_date"] = meta.get("publication_date")
                enriched["publication_year"] = meta.get("publication_year")
                enriched["source"] = meta.get("source")
            enriched_papers.append(enriched)

        return {
            "papers": enriched_papers,
            "synthesis": result.get("synthesis", ""),
        }
    except GroqConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except (GroqAPIError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))
