import asyncio
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import get_settings

ARXIV_API_URL = "https://export.arxiv.org/api/query"
SEMANTIC_SCHOLAR_URL = "https://api.semanticscholar.org/graph/v1/paper/search"


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def normalize_publication_date(
    raw_date: Optional[str], fallback_year: Optional[int] = None
) -> Tuple[Optional[str], Optional[int]]:
    """
    Preserve API publication date without fabricating missing month/day components.
    Returns (normalized_date_str, publication_year).
    """
    text = (raw_date or "").strip()
    if text:
        full_match = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T\s].*)?$", text)
        if full_match:
            y, m, d = (
                int(full_match.group(1)),
                int(full_match.group(2)),
                int(full_match.group(3)),
            )
            if 1 <= m <= 12 and 1 <= d <= 31:
                return f"{y:04d}-{m:02d}-{d:02d}", fallback_year or y

        ym_match = re.match(r"^(\d{4})-(\d{2})$", text)
        if ym_match:
            y, m = int(ym_match.group(1)), int(ym_match.group(2))
            if 1 <= m <= 12:
                return f"{y:04d}-{m:02d}", fallback_year or y

        y_match = re.match(r"^(\d{4})$", text)
        if y_match:
            y = int(y_match.group(1))
            return str(y), fallback_year or y

    if isinstance(fallback_year, int) and 1000 <= fallback_year <= 9999:
        return None, fallback_year

    return None, None


def publication_sort_value(
    publication_date: Optional[str], publication_year: Optional[int]
) -> Optional[int]:
    """
    Convert publication metadata into a comparable YYYYMMDD integer.
    """
    norm_date, year = normalize_publication_date(
        publication_date, publication_year
    )

    if norm_date:
        parts = norm_date.split("-")
        if len(parts) == 3:
            return (
                int(parts[0]) * 10000
                + int(parts[1]) * 100
                + int(parts[2])
            )
        if len(parts) == 2:
            return int(parts[0]) * 10000 + int(parts[1]) * 100
        if len(parts) == 1 and parts[0].isdigit():
            return int(parts[0]) * 10000

    if year:
        return int(year) * 10000

    return None


def sort_papers_by_publication_date(
    papers: List[Any], order: str = "newest"
) -> List[Any]:
    """
    Sort papers by publication date.
    Papers without dates always appear at the bottom.
    """
    dated: List[Tuple[int, Any]] = []
    undated: List[Any] = []

    for item in papers:
        if isinstance(item, dict):
            p_date = item.get("publication_date")
            p_year = item.get("publication_year")
        else:
            p_date = getattr(item, "publication_date", None)
            p_year = getattr(item, "publication_year", None)

        val = publication_sort_value(p_date, p_year)

        if val is None:
            undated.append(item)
        else:
            dated.append((val, item))

    reverse = order != "oldest"
    dated.sort(key=lambda pair: pair[0], reverse=reverse)

    return [pair[1] for pair in dated] + undated


def _compute_relevance_score(
    query_terms: List[str],
    title: str,
    abstract: str,
    year: Optional[int],
    citation_count: Optional[int],
) -> float:
    title_l = (title or "").lower()
    abstract_l = (abstract or "").lower()

    if not query_terms:
        return 0.5

    title_hits = sum(1 for t in query_terms if t in title_l)
    abstract_hits = sum(1 for t in query_terms if t in abstract_l)

    term_score = (
        title_hits * 2.0 + abstract_hits * 1.0
    ) / max(len(query_terms) * 3.0, 1.0)

    recency_boost = 0.0

    if year and year >= 2022:
        recency_boost = 0.12
    elif year and year >= 2019:
        recency_boost = 0.06

    citation_boost = 0.0

    if citation_count and citation_count > 0:
        citation_boost = min(
            0.15, (citation_count ** 0.3) * 0.02
        )

    return round(
        min(1.0, term_score * 0.8 + recency_boost + citation_boost),
        4,
    )


async def search_arxiv(
    query: str, max_results: int = 10
) -> Tuple[List[Dict[str, Any]], Optional[str]]:

    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    try:
        async with httpx.AsyncClient(
            timeout=25.0, follow_redirects=True
        ) as client:
            resp = await client.get(ARXIV_API_URL, params=params)

        if resp.status_code != 200:
            return [], f"arXiv API returned HTTP {resp.status_code}"

        root = ET.fromstring(resp.text)

        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "arxiv": "http://arxiv.org/schemas/atom",
        }

        papers: List[Dict[str, Any]] = []

        for entry in root.findall("atom:entry", ns):
            raw_id = (
                entry.findtext(
                    "atom:id", default="", namespaces=ns
                ) or ""
            ).strip()

            arxiv_id = (
                raw_id.split("/abs/")[-1]
                if "/abs/" in raw_id
                else raw_id
            )

            title = re.sub(
                r"\s+",
                " ",
                entry.findtext(
                    "atom:title", default="", namespaces=ns
                ) or "",
            ).strip()

            abstract = re.sub(
                r"\s+",
                " ",
                entry.findtext(
                    "atom:summary", default="", namespaces=ns
                ) or "",
            ).strip()

            published = (
                entry.findtext(
                    "atom:published", default="", namespaces=ns
                ) or ""
            ).strip()

            if not published:
                published = (
                    entry.findtext(
                        "atom:updated", default="", namespaces=ns
                    ) or ""
                ).strip()

            pub_date, pub_year = normalize_publication_date(
                published
            )

            authors = []

            for author_el in entry.findall("atom:author", ns):
                name = (
                    author_el.findtext(
                        "atom:name", default="", namespaces=ns
                    ) or ""
                ).strip()

                if name:
                    authors.append(name)

            doi_el = entry.find("arxiv:doi", ns)

            doi = (
                doi_el.text.strip()
                if doi_el is not None and doi_el.text
                else None
            )

            url = raw_id

            for link_el in entry.findall("atom:link", ns):
                if (
                    link_el.attrib.get("rel") == "alternate"
                    and link_el.attrib.get("href")
                ):
                    url = link_el.attrib["href"]
                    break

            if not title:
                continue

            papers.append(
                {
                    "title": title,
                    "authors": authors,
                    "abstract": abstract,
                    "publication_year": pub_year,
                    "publication_date": pub_date or None,
                    "doi": doi,
                    "arxiv_id": arxiv_id or None,
                    "semantic_scholar_id": None,
                    "url": url or None,
                    "source": "arxiv",
                    "citation_count": None,
                }
            )

        return papers, None

    except Exception as exc:
        return [], f"arXiv API request failed: {exc}"


async def search_semantic_scholar(
    query: str, max_results: int = 10
) -> Tuple[List[Dict[str, Any]], Optional[str]]:

    settings = get_settings()

    headers: Dict[str, str] = {
        "User-Agent": "ResearchPilot/1.0"
    }

    if settings.SEMANTIC_SCHOLAR_API_KEY:
        headers["x-api-key"] = settings.SEMANTIC_SCHOLAR_API_KEY

    params = {
        "query": query,
        "limit": min(max_results, 25),
        "fields": (
            "title,abstract,authors,year,publicationDate,"
            "externalIds,url,citationCount"
        ),
    }

    last_err: Optional[str] = None

    for attempt in range(1, 3):
        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.get(
                    SEMANTIC_SCHOLAR_URL,
                    params=params,
                    headers=headers,
                )

            if resp.status_code == 200:
                data = resp.json()

                papers: List[Dict[str, Any]] = []

                for item in data.get("data", []):
                    title = (item.get("title") or "").strip()

                    if not title:
                        continue

                    ext_ids = item.get("externalIds") or {}

                    authors = [
                        a.get("name", "").strip()
                        for a in (item.get("authors") or [])
                        if a.get("name")
                    ]

                    pub_date, pub_year = normalize_publication_date(
                        item.get("publicationDate"),
                        item.get("year"),
                    )

                    papers.append(
                        {
                            "title": title,
                            "authors": authors,
                            "abstract": (
                                item.get("abstract") or ""
                            ).strip(),
                            "publication_year": pub_year,
                            "publication_date": pub_date,
                            "doi": ext_ids.get("DOI"),
                            "arxiv_id": ext_ids.get("ArXiv"),
                            "semantic_scholar_id": item.get("paperId"),
                            "url": (
                                item.get("url")
                                or (
                                    f"https://doi.org/{ext_ids['DOI']}"
                                    if ext_ids.get("DOI")
                                    else None
                                )
                            ),
                            "source": "semantic_scholar",
                            "citation_count": item.get(
                                "citationCount"
                            ),
                        }
                    )

                return papers, None

            if resp.status_code == 429 and attempt < 2:
                await asyncio.sleep(5.0)
                continue

            last_err = (
                f"Semantic Scholar API returned HTTP "
                f"{resp.status_code}"
            )
            break

        except Exception as exc:
            last_err = (
                f"Semantic Scholar API request failed: {exc}"
            )

            if attempt < 2:
                await asyncio.sleep(2.0)

    return [], last_err


async def search_academic_papers(
    query: str,
    keywords: Optional[List[str]] = None,
    sources: Optional[List[str]] = None,
    max_results: int = 10,
) -> Dict[str, Any]:

    sources = sources or ["arxiv", "semantic_scholar"]

    search_query = query.strip()

    if keywords:
        extra = " ".join(
            [k.strip() for k in keywords[:4] if k.strip()]
        )

        if extra and extra.lower() not in search_query.lower():
            search_query = f"{search_query} {extra}"

    # Query providers sequentially to reduce simultaneous API bursts.
    results = []
    task_names = []

    if "arxiv" in sources:
        result = await search_arxiv(
            search_query,
            max_results=max_results,
        )

        results.append(result)
        task_names.append("arxiv")

    if "semantic_scholar" in sources:
        # Pause before contacting the second provider.
        if results:
            await asyncio.sleep(3.0)

        result = await search_semantic_scholar(
            search_query,
            max_results=max_results,
        )

        results.append(result)
        task_names.append("semantic_scholar")

    raw_papers: List[Dict[str, Any]] = []
    errors: Dict[str, str] = {}

    for name, (papers, err) in zip(task_names, results):
        if err:
            errors[name] = err

        raw_papers.extend(papers)

    # Deduplicate by DOI, arXiv ID, or normalized title.
    seen_dois = set()
    seen_arxiv = set()
    seen_titles = set()

    deduped: List[Dict[str, Any]] = []

    query_terms = [
        t
        for t in re.findall(r"[a-z0-9]{3,}", search_query.lower())
        if t not in {
            "the",
            "and",
            "for",
            "with",
            "from",
            "using",
            "into",
            "about",
        }
    ]

    for paper in raw_papers:
        norm_title = _normalize_title(paper["title"])

        doi = (paper.get("doi") or "").lower().strip()

        arxiv_id = (
            (paper.get("arxiv_id") or "").split("v")[0].strip()
        )

        if doi and doi in seen_dois:
            continue

        if arxiv_id and arxiv_id in seen_arxiv:
            continue

        if norm_title in seen_titles:
            continue

        if doi:
            seen_dois.add(doi)

        if arxiv_id:
            seen_arxiv.add(arxiv_id)

        seen_titles.add(norm_title)

        paper["relevance_score"] = _compute_relevance_score(
            query_terms=query_terms,
            title=paper["title"],
            abstract=paper["abstract"],
            year=paper.get("publication_year"),
            citation_count=paper.get("citation_count"),
        )

        deduped.append(paper)

    # Sort by relevance first, then publication year descending.
    deduped.sort(
        key=lambda p: (
            p.get("relevance_score", 0.0),
            p.get("publication_year") or 0,
        ),
        reverse=True,
    )

    return {
        "papers": deduped[:max_results],
        "errors": errors,
        "query_used": search_query,
    }