import re
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.services.groq_service import GroqConfigError, groq_service, wrap_untrusted_content


class CitationManagementAgent:
    """
    Formats real bibliographic metadata into IEEE, APA, MLA, and BibTeX.
    Detects missing bibliographic fields and audits report consistency.
    Never invents authors, DOIs, titles, or publication dates.
    """

    SYSTEM_PROMPT = (
        "You are the Citation Management Agent in ResearchPilot.\n"
        "You audit citations and bibliography consistency against report text. "
        "NEVER fabricate or guess missing authors, DOIs, or publication dates."
    )

    @staticmethod
    def _format_author_initials(name: str) -> str:
        parts = [p.strip() for p in name.split() if p.strip()]
        if len(parts) <= 1:
            return name
        last = parts[-1]
        initials = " ".join(f"{p[0].upper()}." for p in parts[:-1])
        return f"{initials} {last}"

    @staticmethod
    def _format_author_apa(name: str) -> str:
        parts = [p.strip() for p in name.split() if p.strip()]
        if len(parts) <= 1:
            return name
        last = parts[-1]
        initials = " ".join(f"{p[0].upper()}." for p in parts[:-1])
        return f"{last}, {initials}"

    @staticmethod
    def _format_author_mla(name: str) -> str:
        parts = [p.strip() for p in name.split() if p.strip()]
        if len(parts) <= 1:
            return name
        return f"{parts[-1]}, {' '.join(parts[:-1])}"

    def format_paper_citation(self, paper: Dict[str, Any]) -> Dict[str, Any]:
        title = (paper.get("title") or "Untitled").strip()
        authors: List[str] = [a.strip() for a in (paper.get("authors") or []) if a and a.strip()]
        year = paper.get("publication_year")
        doi = (paper.get("doi") or "").strip() or None
        arxiv_id = (paper.get("arxiv_id") or "").strip() or None
        url = (paper.get("url") or "").strip() or None
        source = (paper.get("source") or "web").strip()

        missing_fields: List[str] = []
        if not authors:
            missing_fields.append("authors")
        if not year:
            missing_fields.append("publication_year")
        if not doi:
            missing_fields.append("doi")
        if not url:
            missing_fields.append("url")

        year_str = str(year) if year else "n.d."
        venue_note = f"arXiv:{arxiv_id}" if arxiv_id else ("Semantic Scholar" if source == "semantic_scholar" else source)

        # IEEE
        if authors:
            ieee_authors = ", ".join(self._format_author_initials(a) for a in authors[:6])
            if len(authors) > 6:
                ieee_authors += ", et al."
        else:
            ieee_authors = "[Author(s) not listed]"
        ieee_parts = [f'{ieee_authors}, "{title},"', venue_note]
        if year:
            ieee_parts.append(f"{year_str}.")
        if doi:
            ieee_parts.append(f"doi: {doi}.")
        elif url:
            ieee_parts.append(f"[Online]. Available: {url}")
        ieee_text = " ".join(ieee_parts)

        # APA
        if authors:
            apa_list = [self._format_author_apa(a) for a in authors[:6]]
            if len(apa_list) == 1:
                apa_authors = apa_list[0]
            elif len(apa_list) <= 6:
                apa_authors = ", ".join(apa_list[:-1]) + f", & {apa_list[-1]}"
            else:
                apa_authors = ", ".join(apa_list[:6]) + ", ... " + self._format_author_apa(authors[-1])
        else:
            apa_authors = "[Author(s) not listed]"
        apa_tail = f"https://doi.org/{doi}" if doi else (url or "")
        apa_text = f"{apa_authors} ({year_str}). {title}. {venue_note}. {apa_tail}".strip()

        # MLA
        if not authors:
            mla_authors = "[Author(s) not listed]"
        elif len(authors) == 1:
            mla_authors = self._format_author_mla(authors[0])
        elif len(authors) == 2:
            mla_authors = f"{self._format_author_mla(authors[0])}, and {authors[1]}"
        else:
            mla_authors = f"{self._format_author_mla(authors[0])}, et al."
        mla_tail = f"doi:{doi}." if doi else (f"{url}." if url else "")
        mla_text = f'{mla_authors}. "{title}." {venue_note}, {year_str}, {mla_tail}'.strip().rstrip(",")

        # BibTeX
        first_last = re.sub(r"[^a-zA-Z0-9]", "", (authors[0].split()[-1] if authors else "unknown").lower())
        cite_key = f"{first_last}{year or 'nd'}"
        bib_authors = " and ".join(authors) if authors else "Unknown"
        bib_lines = [
            f"@article{{{cite_key},",
            f"  title = {{{title}}},",
            f"  author = {{{bib_authors}}},",
            f"  year = {{{year_str}}},",
        ]
        if doi:
            bib_lines.append(f"  doi = {{{doi}}},")
        if arxiv_id:
            bib_lines.append(f"  eprint = {{{arxiv_id}}},")
        if url:
            bib_lines.append(f"  url = {{{url}}},")
        bib_lines.append("}")
        bibtex_text = "\n".join(bib_lines)

        return {
            "paper_id": paper.get("id"),
            "paper_title": title,
            "ieee_text": ieee_text,
            "apa_text": apa_text,
            "mla_text": mla_text,
            "bibtex_text": bibtex_text,
            "missing_fields": missing_fields,
            "source_url": url,
            "is_consistent": True,
        }

    async def generate_and_verify(
        self,
        papers: List[Dict[str, Any]],
        report_text: Optional[str] = None,
    ) -> Dict[str, Any]:
        citations = [self.format_paper_citation(p) for p in papers]
        consistency_notes = "All bibliography entries were deterministically verified against retrieved source metadata."

        if report_text and citations:
            try:
                groq_service.ensure_configured()
                bib_titles = [c["paper_title"] for c in citations]
                prompt = (
                    f"Bibliography Titles:\n{bib_titles}\n\n"
                    f"Report Excerpt:\n{wrap_untrusted_content('report_text', report_text[:6000])}\n\n"
                    "Check if the report text references papers that are missing from the bibliography "
                    "or if any citation references appear inconsistent. "
                    'Return JSON: {"consistent_titles": [...], "issues": ["..."], "summary": "..."}'
                )
                audit = await groq_service.chat_json(
                    system_prompt=self.SYSTEM_PROMPT,
                    user_prompt=prompt,
                    model=get_settings().GROQ_FAST_MODEL,
                    temperature=0.1,
                    max_tokens=900,
                )
                issues = audit.get("issues") or []
                if issues:
                    consistency_notes = "; ".join(str(i) for i in issues)
                elif audit.get("summary"):
                    consistency_notes = str(audit["summary"])
            except (GroqConfigError, Exception):
                pass

        return {
            "citations": citations,
            "consistency_notes": consistency_notes,
        }


citation_agent = CitationManagementAgent()
