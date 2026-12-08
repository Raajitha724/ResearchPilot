from typing import Any, Dict, List

from app.services.groq_service import groq_service, wrap_untrusted_content


class ResearchGapIdentificationAgent:
    """
    Analyzes multiple paper summaries to identify potential research gaps,
    recurring limitations, underexplored directions, and suggested research questions.
    """

    SYSTEM_PROMPT = (
        "You are the Research Gap Identification Agent in ResearchPilot.\n"
        "Compare multiple academic paper summaries to identify recurring limitations, "
        "methodological blind spots, dataset/evaluation constraints, and underexplored areas.\n"
        "CRITICAL RULE: Present all gaps strictly as *potential gaps based on the analyzed literature* "
        "(e.g., 'Within the analyzed papers, ...'), NEVER as absolute claims that no research exists anywhere."
    )

    async def identify_gaps(
        self,
        topic: str,
        summaries: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        groq_service.ensure_configured()
        if not summaries:
            raise ValueError("At least one paper summary is required to analyze research gaps.")

        compact_summaries = [
            {
                "title": s.get("title", "Untitled"),
                "objective": s.get("research_objective", ""),
                "methodology": s.get("methodology", ""),
                "dataset": s.get("dataset", ""),
                "results": s.get("results", ""),
                "limitations": s.get("limitations", ""),
            }
            for s in summaries[:12]
        ]

        prompt = (
            f"Research Topic: {topic}\n\n"
            f"Analyzed Paper Summaries:\n"
            f"{wrap_untrusted_content('paper_summaries', str(compact_summaries))}\n\n"
            "Identify 3 to 5 distinct potential research gaps based on comparing these summaries.\n"
            "Return JSON with schema:\n"
            "{\n"
            '  "gaps": [\n'
            "    {\n"
            '      "gap_title": "Concise title of the potential gap",\n'
            '      "description": "Detailed explanation framed as a potential gap in the analyzed literature",\n'
            '      "why_it_matters": "Academic and practical significance",\n'
            '      "supporting_papers": ["Exact paper title 1", "Exact paper title 2"],\n'
            '      "future_directions": ["Direction 1", "Direction 2"],\n'
            '      "research_questions": ["RQ1: ...?", "RQ2: ...?"]\n'
            "    }\n"
            "  ]\n"
            "}"
        )

        data = await groq_service.chat_json(
            system_prompt=self.SYSTEM_PROMPT,
            user_prompt=prompt,
            temperature=0.2,
            max_tokens=2600,
        )

        raw_gaps = data.get("gaps") or data.get("items") or []
        normalized: List[Dict[str, Any]] = []
        for g in raw_gaps:
            if not isinstance(g, dict) or not g.get("gap_title"):
                continue
            normalized.append(
                {
                    "gap_title": str(g.get("gap_title", "")).strip(),
                    "description": str(g.get("description", "")).strip(),
                    "why_it_matters": str(g.get("why_it_matters", "")).strip(),
                    "supporting_papers": [str(x) for x in (g.get("supporting_papers") or [])],
                    "future_directions": [str(x) for x in (g.get("future_directions") or [])],
                    "research_questions": [str(x) for x in (g.get("research_questions") or [])],
                }
            )
        return normalized


research_gap_agent = ResearchGapIdentificationAgent()
