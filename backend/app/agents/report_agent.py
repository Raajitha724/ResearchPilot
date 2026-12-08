from typing import Any, Dict, List

from app.services.groq_service import groq_service, wrap_untrusted_content


class ReportGenerationAgent:
    """
    Synthesizes outputs from all specialized agents into a 13-section academic research report.
    Clearly marks AI-generated proposals and expected outcomes; never fabricates experimental results.
    """

    SYSTEM_PROMPT = (
        "You are the Report Generation Agent in ResearchPilot.\n"
        "Synthesize an academic research report strictly from the provided paper summaries, "
        "potential research gaps, recommended methodology, and verified citations.\n"
        "CRITICAL RULES:\n"
        "1. Do NOT invent experimental results, numbers, or fake citations.\n"
        "2. Explicitly label Proposed Methodology and Expected Outcomes as AI-generated recommendations/projections.\n"
        "3. Frame research gaps as potential gaps based on the analyzed literature."
    )

    SECTION_KEYS = [
        "title",
        "abstract",
        "introduction",
        "problem_statement",
        "research_objectives",
        "literature_review",
        "comparative_analysis",
        "identified_research_gaps",
        "proposed_methodology",
        "expected_outcomes",
        "limitations",
        "conclusion",
        "references",
    ]

    async def generate_report(
        self,
        project_title: str,
        topic: str,
        objectives: str,
        domain: str,
        summaries: List[Dict[str, Any]],
        gaps: List[Dict[str, Any]],
        methodology: Dict[str, Any],
        citations: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        groq_service.ensure_configured()

        refs_list = [c.get("ieee_text") or c.get("apa_text") or c.get("paper_title") for c in citations]

        context_payload = {
            "project_title": project_title,
            "topic": topic,
            "objectives": objectives,
            "domain": domain,
            "paper_summaries": [
                {
                    "title": s.get("title"),
                    "objective": s.get("research_objective"),
                    "methodology": s.get("methodology"),
                    "dataset": s.get("dataset"),
                    "results": s.get("results"),
                    "limitations": s.get("limitations"),
                }
                for s in summaries[:10]
            ],
            "potential_gaps": gaps[:6],
            "recommended_methodology": methodology,
            "verified_references": refs_list,
        }

        prompt = (
            f"Research Context:\n{wrap_untrusted_content('research_context', str(context_payload))}\n\n"
            "Generate a complete, cohesive 13-section academic research report in JSON.\n"
            "Exact JSON keys required:\n"
            "{\n"
            '  "title": "Formal academic report title",\n'
            '  "abstract": "Concise structured abstract",\n'
            '  "introduction": "Background and motivation",\n'
            '  "problem_statement": "Clear formulation of the problem",\n'
            '  "research_objectives": "Numbered or structured objectives",\n'
            '  "literature_review": "Synthesis of the analyzed papers",\n'
            '  "comparative_analysis": "Comparison of methodologies, datasets, and findings across analyzed papers",\n'
            '  "identified_research_gaps": "Potential research gaps grounded in the analyzed literature",\n'
            '  "proposed_methodology": "[AI-Recommended Proposal] Detailed proposed methodology based on the gaps",\n'
            '  "expected_outcomes": "[AI-Projected Outcomes] Anticipated contributions and outcomes (explicitly noted as projections, not observed results)",\n'
            '  "limitations": "Scope and literature coverage limitations",\n'
            '  "conclusion": "Summary and concluding remarks",\n'
            '  "references": "Formatted numbered reference list matching the verified references"\n'
            "}"
        )

        data = await groq_service.chat_json(
            system_prompt=self.SYSTEM_PROMPT,
            user_prompt=prompt,
            temperature=0.2,
            max_tokens=4000,
        )

        sections: Dict[str, Any] = {}
        for key in self.SECTION_KEYS:
            val = data.get(key, "")
            if isinstance(val, list):
                val = "\n".join(str(x) for x in val)
            elif isinstance(val, dict):
                val = "\n".join(f"{k}: {v}" for k, v in val.items())
            sections[key] = str(val or "").strip()

        if not sections.get("title"):
            sections["title"] = f"Research Report: {project_title}"
        if refs_list and (not sections.get("references") or len(sections["references"]) < 20):
            sections["references"] = "\n".join(f"[{i+1}] {r}" for i, r in enumerate(refs_list))

        return sections

    async def regenerate_section(
        self,
        report_title: str,
        section_key: str,
        current_sections: Dict[str, Any],
        instructions: str = "",
    ) -> str:
        groq_service.ensure_configured()
        if section_key not in self.SECTION_KEYS:
            raise ValueError(f"Unknown report section: {section_key}")

        prompt = (
            f"Report Title: {report_title}\n"
            f"Section to Regenerate: {section_key}\n"
            f"User Instructions: {instructions or 'Improve clarity, academic rigor, and grounding.'}\n"
            f"Existing Report Context:\n{wrap_untrusted_content('report_sections', str(current_sections)[:7000])}\n\n"
            f"Rewrite ONLY the '{section_key}' section. Do not fabricate experimental results.\n"
            'Return JSON: {"content": "..."}'
        )
        data = await groq_service.chat_json(
            system_prompt=self.SYSTEM_PROMPT,
            user_prompt=prompt,
            temperature=0.2,
            max_tokens=1800,
        )
        return str(data.get("content") or "").strip()


report_agent = ReportGenerationAgent()
