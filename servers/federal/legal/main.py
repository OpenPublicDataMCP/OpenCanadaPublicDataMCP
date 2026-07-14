"""Canadian Legal Data MCP server — A2AJ (Access to Algorithmic Justice).

Wraps api.a2aj.ca — free open access to 191K+ Canadian court decisions +
10.8K laws and regulations. Bilingual (EN + FR) full-text search with
boolean operators, phrase matching, wildcards, proximity. Datasets:
Supreme Court, Federal Court, provincial appellate + trial courts,
Canadian Human Rights Tribunal, federal statutes, federal regulations.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://api.a2aj.ca"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-legal-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-legal")


def safe_tool(_fn=None, /):
    def _wrap(fn):
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            try:
                return await fn(*args, **kwargs)
            except httpx.TimeoutException:
                err = f"upstream timeout after {TIMEOUT}s"
            except httpx.HTTPStatusError as e:
                err = f"upstream HTTP {e.response.status_code}"
            except httpx.RequestError as e:
                err = f"network error: {type(e).__name__}"
            except Exception as e:
                err = f"internal: {type(e).__name__}: {e}"[:200]
            return {"error": err}
        return mcp.tool()(wrapper)
    return _wrap(_fn) if _fn is not None else _wrap


async def _get(path: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{BASE}{path}", params=params or {})
        r.raise_for_status()
    return r.json()


def _proj(r: dict) -> dict:
    return {
        "dataset": r.get("dataset"),
        "citation_en": r.get("citation_en"),
        "name_en": r.get("name_en"),
        "citation_fr": r.get("citation_fr"),
        "name_fr": r.get("name_fr"),
        "date_en": r.get("document_date_en"),
        "date_fr": r.get("document_date_fr"),
        "url_en": r.get("url_en"),
        "url_fr": r.get("url_fr"),
        "num_cases_cited": len(r.get("cases_cited_en") or []),
        "num_cases_citing": len(r.get("cases_citing_en") or []),
    }


@safe_tool
async def search_legal(query: str, dataset: str | None = None,
                        doc_type: str | None = None,
                        start_date: str | None = None,
                        end_date: str | None = None,
                        search_language: str = "en",
                        sort_results: str = "default",
                        size: int = 10) -> list[dict]:
    """Search 191K+ Canadian court decisions + 10.8K laws.

    query: supports boolean AND/OR/NOT, "phrases", wildcards*, proximity NEAR/n.
      French uses ET/OU/NON.
    dataset: filter to a specific court/statute source (e.g. 'SCC', 'FCA',
      'BCCA', 'ONCA'). Use list_datasets() to see options.
    doc_type: 'case' or 'statute'.
    start_date / end_date: 'YYYY-MM-DD'.
    search_language: 'en' or 'fr'.
    sort_results: 'default' (relevance) | 'newest_first' | 'oldest_first'.
    """
    params: dict = {"query": query, "size": size,
                     "search_language": search_language,
                     "sort_results": sort_results}
    if dataset:
        params["dataset"] = dataset
    if doc_type:
        params["doc_type"] = doc_type
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    d = await _get("/search", params)
    return [_proj(r) for r in d.get("results", [])]


@safe_tool
async def get_full_text(citation: str, language: str = "en") -> dict:
    """Fetch the full text of a case or statute by citation.

    citation: e.g. '2023 FCA 241' (English) or the French equivalent.
    language: 'en' or 'fr'.
    """
    d = await _get("/fetch", {"citation": citation, "output_language": language})
    return {
        "citation": citation,
        "language": language,
        "name": d.get("name") or d.get(f"name_{language}"),
        "date": d.get(f"document_date_{language}"),
        "text": (d.get(f"body_{language}") or d.get("body") or d.get("text")
                 or d.get(f"content_{language}") or "")[:8000],
    }


@safe_tool
async def list_datasets() -> list[dict]:
    """List every court/tribunal/statute dataset A2AJ indexes."""
    d = await _get("/coverage")
    return [{
        "dataset": r.get("dataset"),
        "description_en": r.get("description_en"),
        "earliest": r.get("earliest_document_date"),
        "latest": r.get("latest_document_date"),
        "count": r.get("number_of_documents"),
    } for r in d.get("results", [])]


@safe_tool
async def get_legal_stats() -> dict:
    """Portal-wide totals."""
    d = await _get("/coverage")
    total_docs = sum((r.get("number_of_documents") or 0) for r in d.get("results", []))
    return {
        "portal": BASE,
        "datasets": len(d.get("results", [])),
        "total_documents": total_docs,
    }


if __name__ == "__main__":
    mcp.run()
