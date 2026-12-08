import asyncio
import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.services.research_apis import search_academic_papers


async def main():
    res = await search_academic_papers(
        query="generative AI healthcare",
        keywords=["clinical", "LLM"],
        sources=["arxiv", "semantic_scholar"],
        max_results=5,
    )
    print("Query used:", res["query_used"])
    print("Errors:", res["errors"])
    print("Papers count:", len(res["papers"]))
    for idx, p in enumerate(res["papers"], 1):
        print(f"  {idx}. [{p['source']}] ({p.get('publication_year')}) {p['title'][:80]}")


if __name__ == "__main__":
    asyncio.run(main())
