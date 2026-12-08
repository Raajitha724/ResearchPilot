from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.services.groq_service import GroqConfigError, groq_service, wrap_untrusted_content
from app.services.research_apis import search_academic_papers


class LiteratureDiscoveryAgent:
    """
    Discovers real academic papers from arXiv and Semantic Scholar,
    refines search terms when Groq is available, deduplicates, and filters by relevance.
    Never fabricates papers or metadata.
    """

    SYSTEM_PROMPT = (
        "You are the Literature Discovery Agent in ResearchPilot.\n"
        "Your job is to convert a user's research topic/query into effective academic search keywords "
        "and evaluate retrieved real paper abstracts for relevance.\n"
        "NEVER invent or fabricate any paper titles, authors, DOIs, or publication dates."
    )

    async def expand_query(self, query: str, keywords: Optional[List[str]] = None) -> List[str]:
        try:
            groq_service.ensure_configured()
        except GroqConfigError:
            return [query]

        user_prompt = (
            f"Research query: {query}\n"
            f"User keywords: {', '.join(keywords or [])}\n\n"
            "Return JSON with:\n"
            '{"primary_query": "concise academic search query (3-6 words)", '
            '"secondary_query": "alternative academic search query (3-6 words)"}'
        )
        try:
            data = await groq_service.chat_json(
                system_prompt=self.SYSTEM_PROMPT,
                user_prompt=user_prompt,
                model=get_settings().GROQ_FAST_MODEL,
                temperature=0.1,
                max_tokens=700,
            )
            queries = [data.get("primary_query"), data.get("secondary_query"), query]
            cleaned = []
            for q in queries:
                if isinstance(q, str) and q.strip() and q.strip() not in cleaned:
                    cleaned.append(q.strip())
            return cleaned[:2] or [query]
        except Exception:
            return [query]

    async def discover_papers(
        self,
        query: str,
        keywords: Optional[List[str]] = None,
        sources: Optional[List[str]] = None,
        max_results: int = 10,
        use_llm_query_expansion: bool = True,
    ) -> Dict[str, Any]:
        search_queries = (
            await self.expand_query(query, keywords)
            if use_llm_query_expansion
            else [query]
        )

        combined_papers: List[Dict[str, Any]] = []
        all_errors: Dict[str, str] = {}
        seen_keys = set()

        for sq in search_queries:
            res = await search_academic_papers(
                query=sq,
                keywords=keywords if sq == query else None,
                sources=sources,
                max_results=max_results,
            )
            for k, v in res.get("errors", {}).items():
                all_errors[k] = v
            for p in res.get("papers", []):
                key = (p.get("doi") or p.get("arxiv_id") or p["title"].lower()).strip()
                if key not in seen_keys:
                    seen_keys.add(key)
                    combined_papers.append(p)

        # Sort by relevance and publication year
        combined_papers.sort(
            key=lambda p: (p.get("relevance_score", 0.0), p.get("publication_year") or 0),
            reverse=True,
        )
        selected = combined_papers[:max_results]

        # Optional LLM relevance filtering/annotation if papers exist and Groq configured
        if selected and use_llm_query_expansion:
            try:
                groq_service.ensure_configured()
                selected = await self._rerank_with_groq(query, selected)
            except Exception:
                pass

        return {
            "papers": selected,
            "errors": all_errors,
            "queries_executed": search_queries,
        }

    async def _rerank_with_groq(
        self, query: str, papers: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        compact = [
            {
                "idx": i,
                "title": p["title"],
                "year": p.get("publication_year"),
                "abstract": (p.get("abstract") or "")[:450],
            }
            for i, p in enumerate(papers)
        ]
        user_prompt = (
            f"Research Topic: {query}\n\n"
            f"Candidate Papers:\n{wrap_untrusted_content('paper_candidates', str(compact))}\n\n"
            "Score each paper index from 0.0 to 1.0 for relevance to the research topic. "
            'Return JSON: {"scores": [{"idx": 0, "score": 0.92}]}'
        )
        data = await groq_service.chat_json(
            system_prompt=self.SYSTEM_PROMPT,
            user_prompt=user_prompt,
            model=get_settings().GROQ_FAST_MODEL,
            temperature=0.1,
            max_tokens=1000,
        )
        score_map = {}
        for item in data.get("scores", []):
            if isinstance(item, dict) and "idx" in item and "score" in item:
                try:
                    score_map[int(item["idx"])] = max(0.0, min(1.0, float(item["score"])))
                except (TypeError, ValueError):
                    pass

        for i, p in enumerate(papers):
            if i in score_map:
                p["relevance_score"] = round(
                    0.65 * score_map[i] + 0.35 * p.get("relevance_score", 0.5), 4
                )

        papers.sort(
            key=lambda p: (p.get("relevance_score", 0.0), p.get("publication_year") or 0),
            reverse=True,
        )
        return papers


literature_agent = LiteratureDiscoveryAgent()
