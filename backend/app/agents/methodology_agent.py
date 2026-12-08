from typing import Any, Dict, List

from app.services.groq_service import groq_service, wrap_untrusted_content


class MethodologyRecommendationAgent:
    """
    Recommends suitable academic research methodologies, research designs, datasets,
    algorithms/models, evaluation metrics, and expected challenges.
    Also generates Research Topic Recommendations grounded in analyzed gaps.
    """

    SYSTEM_PROMPT = (
        "You are the Methodology Recommendation Agent in ResearchPilot.\n"
        "Based on the research topic and identified potential research gaps, propose concrete, "
        "scientifically rigorous research methodologies.\n"
        "CRITICAL RULE: Clearly distinguish your AI-generated methodological recommendations "
        "from established empirical findings in the literature."
    )

    async def recommend_methodology(
        self,
        topic: str,
        domain: str,
        gaps: List[Dict[str, Any]],
        focus_note: str = "",
    ) -> Dict[str, Any]:
        groq_service.ensure_configured()

        gaps_text = [
            {
                "gap_title": g.get("gap_title", ""),
                "description": g.get("description", ""),
                "research_questions": g.get("research_questions", []),
            }
            for g in gaps[:8]
        ]

        prompt = (
            f"Research Topic: {topic}\n"
            f"Domain: {domain}\n"
            f"Additional Focus Note: {focus_note or 'None'}\n"
            f"Identified Potential Gaps:\n{wrap_untrusted_content('research_gaps', str(gaps_text))}\n\n"
            "Recommend a comprehensive, actionable research methodology.\n"
            "Return JSON with exact keys:\n"
            "{\n"
            '  "recommended_methodology": "Name/summary of recommended methodology",\n'
            '  "approach_type": "Quantitative | Qualitative | Mixed-Method",\n'
            '  "research_design": "Detailed research design & experimental/study setup",\n'
            '  "data_collection_approach": "How data should be gathered, sampled, and preprocessed",\n'
            '  "suggested_datasets": ["Dataset 1 (why relevant)", "Dataset 2"],\n'
            '  "algorithms_and_models": ["Model/Algorithm 1", "Model/Algorithm 2"],\n'
            '  "tools_and_technologies": ["Tool/Framework 1", "Tool/Framework 2"],\n'
            '  "evaluation_metrics": ["Metric 1", "Metric 2"],\n'
            '  "expected_challenges": ["Challenge 1 & mitigation", "Challenge 2"],\n'
            '  "rationale": "Why this recommended methodology addresses the identified potential gaps (explicitly marked as recommendation)"\n'
            "}"
        )

        data = await groq_service.chat_json(
            system_prompt=self.SYSTEM_PROMPT,
            user_prompt=prompt,
            temperature=0.2,
            max_tokens=2400,
        )

        def _as_list(v: Any) -> List[str]:
            if isinstance(v, list):
                return [str(x).strip() for x in v if str(x).strip()]
            if isinstance(v, str) and v.strip():
                return [v.strip()]
            return []

        return {
            "recommended_methodology": str(
                data.get("recommended_methodology") or "Mixed-Method Empirical Study"
            ).strip(),
            "approach_type": str(data.get("approach_type") or "Mixed-Method").strip(),
            "research_design": str(data.get("research_design") or "").strip(),
            "data_collection_approach": str(data.get("data_collection_approach") or "").strip(),
            "suggested_datasets": _as_list(data.get("suggested_datasets")),
            "algorithms_and_models": _as_list(data.get("algorithms_and_models")),
            "tools_and_technologies": _as_list(data.get("tools_and_technologies")),
            "evaluation_metrics": _as_list(data.get("evaluation_metrics")),
            "expected_challenges": _as_list(data.get("expected_challenges")),
            "rationale": str(data.get("rationale") or "").strip(),
        }

    async def recommend_topics(
        self,
        domain: str,
        current_topic: str,
        gaps: List[Dict[str, Any]],
        summaries: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        groq_service.ensure_configured()

        prompt = (
            f"Domain: {domain}\n"
            f"Current Topic: {current_topic}\n"
            f"Potential Gaps: {wrap_untrusted_content('gaps', str(gaps[:6]))}\n"
            f"Analyzed Papers: {wrap_untrusted_content('papers', str([s.get('title') for s in summaries[:10]]))}\n\n"
            "Suggest 3 to 4 promising, specific research topics based on this domain and literature analysis.\n"
            "Return JSON:\n"
            "{\n"
            '  "topics": [\n'
            "    {\n"
            '      "title": "Proposed research topic title",\n'
            '      "relevance_explanation": "Why this topic is timely and relevant",\n'
            '      "related_gaps": ["Gap 1"],\n'
            '      "research_questions": ["RQ1: ...?"],\n'
            '      "recommended_methodologies": ["Methodology 1"]\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        data = await groq_service.chat_json(
            system_prompt=self.SYSTEM_PROMPT,
            user_prompt=prompt,
            temperature=0.25,
            max_tokens=2000,
        )
        topics = data.get("topics") or []
        results = []
        for t in topics:
            if not isinstance(t, dict) or not t.get("title"):
                continue
            results.append(
                {
                    "title": str(t.get("title")).strip(),
                    "relevance_explanation": str(t.get("relevance_explanation") or "").strip(),
                    "related_gaps": [str(x) for x in (t.get("related_gaps") or [])],
                    "research_questions": [str(x) for x in (t.get("research_questions") or [])],
                    "recommended_methodologies": [
                        str(x) for x in (t.get("recommended_methodologies") or [])
                    ],
                }
            )
        return results


methodology_agent = MethodologyRecommendationAgent()
