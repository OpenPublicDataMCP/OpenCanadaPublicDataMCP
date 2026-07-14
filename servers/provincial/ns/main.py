"""Nova Scotia open data MCP server (Socrata-based).

Wraps data.novascotia.ca via the Socrata Discovery API (federated) scoped
to the NS domain. ~1,270 datasets covering Health, Environment, Business,
Lands, Fishing + Aquaculture, Demographics, Municipalities, and more.

Different from the CKAN-family servers in this repo — Socrata has its own
catalog + query language (SoQL). Nova Scotia is one of ~6 Canadian
provinces that use Socrata instead of CKAN.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

DISCOVERY = "https://api.us.socrata.com/api/catalog/v1"
DOMAIN = "data.novascotia.ca"
PORTAL_URL = "https://data.novascotia.ca"
TIMEOUT = 20.0
UA = {"User-Agent": "ns-opendata-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("ns-opendata")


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
    p = dict(params or {})
    p["domains"] = DOMAIN
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{DISCOVERY}{path}", params=p)
        r.raise_for_status()
    return r.json()


def _summarise(item: dict) -> dict:
    r = item.get("resource", {})
    return {
        "id": r.get("id"),
        "name": r.get("name"),
        "type": r.get("type"),
        "description": (r.get("description") or "")[:400],
        "attribution": r.get("attribution"),
        "columns": r.get("columns_name") or [],
        "last_updated": r.get("data_updated_at"),
        "url": item.get("permalink") or item.get("link"),
    }


# ── Search + fetch ──────────────────────────────────────────────────────

@safe_tool
async def search_ns_datasets(query: str, limit: int = 10) -> list[dict]:
    """Full-text search across ~1,270 Nova Scotia datasets."""
    d = await _get("", {"q": query, "limit": limit})
    return [_summarise(item) for item in d.get("results", [])]


@safe_tool
async def get_ns_dataset(dataset_id: str) -> dict:
    """Metadata for one dataset by Socrata 4x4 ID (e.g. '9fxf-t2tr').

    Returns columns + attribution + last updated + row count.
    """
    d = await _get("", {"ids": dataset_id, "limit": 1})
    results = d.get("results", [])
    if not results:
        return {"error": f"no dataset for id '{dataset_id}'"}
    r = results[0].get("resource", {})
    return {
        "id": r.get("id"),
        "name": r.get("name"),
        "type": r.get("type"),
        "description": (r.get("description") or "")[:1200],
        "attribution": r.get("attribution"),
        "contact_email": r.get("contact_email"),
        "columns": [{"name": n, "field_name": f, "type": t}
                    for n, f, t in zip(r.get("columns_name") or [],
                                       r.get("columns_field_name") or [],
                                       r.get("columns_datatype") or [])],
        "row_count": r.get("columns_datatype") and len(r.get("columns_datatype") or []),
        "last_updated": r.get("data_updated_at"),
        "created": r.get("createdAt"),
        "url": results[0].get("permalink") or results[0].get("link"),
    }


@safe_tool
async def list_recent_ns_datasets(limit: int = 10) -> list[dict]:
    """Most recently updated Nova Scotia datasets."""
    d = await _get("", {"limit": limit, "order": "updatedAt DESC"})
    return [_summarise(item) for item in d.get("results", [])]


@safe_tool
async def list_ns_categories() -> list[dict]:
    """Domain categories used on data.novascotia.ca with dataset counts."""
    d = await _get("/domain_categories")
    return d.get("results", [])


@safe_tool
async def list_ns_datasets_by_category(category: str, limit: int = 10) -> list[dict]:
    """List datasets in a given Nova Scotia category.

    Use list_ns_categories to see valid category names (e.g. 'Health and
    Wellness', 'Environment and Energy', 'Fishing and Aquaculture').
    """
    # Fetch a wider page and filter by classification.domain_category client-side
    # (Socrata Discovery API doesn't accept an exact domain_category filter param)
    d = await _get("", {"limit": min(200, limit * 20)})
    out = []
    for item in d.get("results", []):
        cat = (item.get("classification") or {}).get("domain_category")
        if cat == category:
            out.append(_summarise(item))
            if len(out) >= limit:
                break
    return out


@safe_tool
async def query_ns_dataset(dataset_id: str, limit: int = 10,
                            where: str | None = None,
                            order: str | None = None) -> list[dict]:
    """Query a Nova Scotia dataset via Socrata SoQL — rows-as-JSON.

    dataset_id: Socrata 4x4 ID.
    limit: max rows to return (Socrata caps at 50000 for unauthenticated).
    where: SoQL WHERE clause (e.g. \"county='Halifax'\").
    order: SoQL ORDER BY clause (e.g. 'date_time DESC').
    """
    params = {"$limit": limit}
    if where:
        params["$where"] = where
    if order:
        params["$order"] = order
    url = f"{PORTAL_URL}/resource/{dataset_id}.json"
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
    return r.json()


@safe_tool
async def get_ns_stats() -> dict:
    """Portal-wide counts: datasets + categories."""
    d = await _get("", {"limit": 0, "only": "datasets"})
    cats = await _get("/domain_categories")
    return {
        "total_datasets": d.get("resultSetSize"),
        "total_categories": len(cats.get("results", [])),
        "portal": PORTAL_URL,
    }


if __name__ == "__main__":
    mcp.run()
