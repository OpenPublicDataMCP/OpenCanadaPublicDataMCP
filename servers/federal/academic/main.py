"""Canadian academic + scholarly literature MCP server.

Wraps two well-established free scholarly APIs, filtered to Canadian
scholars + Canadian institutions:
  - OpenAlex (api.openalex.org)  — ~4.4M works by Canadian authors,
    citation graph, open-access status, DOIs.
  - Crossref (api.crossref.org)  — ~936k works with Canada-affiliated
    authors, journal metadata, publisher, DOI.

No API keys. Rate limits are generous (polite pool encouraged).
Fills the "academic literature search" gap Japan's japan-gov-mcp
covers via NDL/CiNii/J-STAGE.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

OPENALEX = "https://api.openalex.org"
CROSSREF = "https://api.crossref.org"
TIMEOUT = 30.0
UA = {
    "User-Agent": "canada-academic-mcp/0.1 (mailto:academic@openpublicdatamcp.example)",
}

mcp = FastMCP("canada-academic")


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


async def _get(url: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url, params=params or {})
        r.raise_for_status()
    return r.json()


# ── OpenAlex projections ──────────────────────────────────────────────

def _oa_work(w: dict) -> dict:
    prim_loc = (w.get("primary_location") or {})
    src = (prim_loc.get("source") or {})
    oa = w.get("open_access") or {}
    return {
        "id": w.get("id"),
        "doi": w.get("doi"),
        "title": w.get("title"),
        "year": w.get("publication_year"),
        "type": w.get("type"),
        "journal": src.get("display_name"),
        "authors": [a.get("author", {}).get("display_name")
                     for a in (w.get("authorships") or [])[:6]],
        "canadian_affiliations": [
            i.get("display_name")
            for a in (w.get("authorships") or [])
            for i in (a.get("institutions") or [])
            if i.get("country_code") == "CA"
        ][:6],
        "cited_by_count": w.get("cited_by_count"),
        "is_open_access": oa.get("is_oa"),
        "oa_url": oa.get("oa_url"),
    }


@safe_tool
async def search_canadian_papers(query: str, year_from: int | None = None,
                                    year_to: int | None = None,
                                    open_access_only: bool = False,
                                    limit: int = 15) -> list[dict]:
    """OpenAlex search restricted to works with a Canadian institutional affiliation.

    query: free-text (title + abstract). Also supports exact-phrase in quotes.
    year_from / year_to: optional 4-digit year bounds.
    open_access_only: return only OA works.
    """
    filters = ["authorships.institutions.country_code:CA"]
    if year_from:
        filters.append(f"publication_year:>{year_from - 1}")
    if year_to:
        filters.append(f"publication_year:<{year_to + 1}")
    if open_access_only:
        filters.append("is_oa:true")
    params = {
        "search": query,
        "filter": ",".join(filters),
        "per-page": min(limit, 50),
        "sort": "cited_by_count:desc",
    }
    d = await _get(f"{OPENALEX}/works", params)
    return [_oa_work(w) for w in d.get("results", [])]


@safe_tool
async def get_top_cited_papers(subject: str | None = None,
                                 year_from: int = 2020,
                                 limit: int = 10) -> list[dict]:
    """Most-cited Canadian scholarly works from a topic slice + year window."""
    filters = ["authorships.institutions.country_code:CA",
                f"publication_year:>{year_from - 1}"]
    params = {
        "filter": ",".join(filters),
        "per-page": min(limit, 50),
        "sort": "cited_by_count:desc",
    }
    if subject:
        params["search"] = subject
    d = await _get(f"{OPENALEX}/works", params)
    return [_oa_work(w) for w in d.get("results", [])]


@safe_tool
async def get_paper_by_doi(doi: str) -> dict:
    """Fetch a single paper by DOI (OpenAlex canonical record)."""
    doi = doi.lstrip("https://doi.org/").lstrip("http://doi.org/")
    d = await _get(f"{OPENALEX}/works/doi:{doi}")
    return _oa_work(d)


@safe_tool
async def search_canadian_institutions(query: str, limit: int = 15) -> list[dict]:
    """Search Canadian universities + research institutions in OpenAlex."""
    params = {
        "search": query,
        "filter": "country_code:CA",
        "per-page": min(limit, 50),
    }
    d = await _get(f"{OPENALEX}/institutions", params)
    return [{
        "id": i.get("id"),
        "name": i.get("display_name"),
        "type": i.get("type"),
        "works_count": i.get("works_count"),
        "cited_by_count": i.get("cited_by_count"),
        "url": i.get("homepage_url"),
    } for i in d.get("results", [])]


# ── Crossref projections ──────────────────────────────────────────────

def _cr_item(it: dict) -> dict:
    return {
        "doi": it.get("DOI"),
        "title": (it.get("title") or [None])[0],
        "type": it.get("type"),
        "publisher": it.get("publisher"),
        "issued": (it.get("issued") or {}).get("date-parts", [[None]])[0][0],
        "container_title": (it.get("container-title") or [None])[0],
        "authors": [f"{a.get('given','')} {a.get('family','')}".strip()
                     for a in (it.get("author") or [])[:6]],
        "reference_count": it.get("reference-count"),
        "cited_by_count": it.get("is-referenced-by-count"),
    }


@safe_tool
async def search_crossref_canadian(query: str,
                                     year_from: int | None = None,
                                     limit: int = 15) -> list[dict]:
    """Crossref search filtered by Canada-affiliated author (query.affiliation=Canada)."""
    params: dict = {
        "query": query,
        "query.affiliation": "Canada",
        "rows": min(limit, 30),
        "sort": "relevance",
    }
    if year_from:
        params["filter"] = f"from-pub-date:{year_from}-01-01"
    d = await _get(f"{CROSSREF}/works", params)
    items = (d.get("message") or {}).get("items", [])
    return [_cr_item(i) for i in items]


@safe_tool
async def get_academic_stats() -> dict:
    """Overview counts."""
    a = await _get(f"{OPENALEX}/works",
                   {"filter": "authorships.institutions.country_code:CA", "per-page": 1})
    b = await _get(f"{OPENALEX}/institutions",
                   {"filter": "country_code:CA", "per-page": 1})
    return {
        "openalex_portal": OPENALEX,
        "crossref_portal": CROSSREF,
        "canadian_works": (a.get("meta") or {}).get("count"),
        "canadian_institutions": (b.get("meta") or {}).get("count"),
    }


if __name__ == "__main__":
    mcp.run()
