"""City of Vancouver open data MCP server (Opendatasoft-based).

Wraps opendata.vancouver.ca via Opendatasoft Explore API v2.1.
~200 datasets across transit, capital plan, city services, geography.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://opendata.vancouver.ca/api/explore/v2.1"
PORTAL_URL = "https://opendata.vancouver.ca"
TIMEOUT = 20.0
UA = {"User-Agent": "van-opendata-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("van-opendata")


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


def _summarise(ds: dict) -> dict:
    metas = (ds.get("metas") or {}).get("default") or {}
    return {
        "id": ds.get("dataset_id"),
        "title": metas.get("title"),
        "publisher": metas.get("publisher"),
        "keyword": metas.get("keyword"),
        "records_count": metas.get("records_count"),
        "last_updated": metas.get("modified"),
        "url": f"{PORTAL_URL}/explore/dataset/{ds.get('dataset_id')}/",
    }


@safe_tool
async def search_van_datasets(query: str, limit: int = 10) -> list[dict]:
    """Full-text search across ~200 Vancouver open datasets."""
    params = {"limit": limit}
    if query:
        params["where"] = f'search("{query}")'
    d = await _get("/catalog/datasets", params)
    return [_summarise(ds) for ds in d.get("results", [])]


@safe_tool
async def get_van_dataset(dataset_id: str) -> dict:
    """Metadata for one Vancouver dataset."""
    d = await _get(f"/catalog/datasets/{dataset_id}")
    return _summarise(d) | {
        "description": ((d.get("metas") or {}).get("default") or {}).get("description", "")[:1200],
        "fields": [{"name": f.get("name"), "label": f.get("label"),
                    "type": f.get("type"), "description": f.get("description")}
                    for f in (d.get("fields") or [])],
    }


@safe_tool
async def list_recent_van_datasets(limit: int = 10) -> list[dict]:
    """Most recently updated Vancouver datasets."""
    d = await _get("/catalog/datasets", {"limit": limit, "order_by": "modified desc"})
    return [_summarise(ds) for ds in d.get("results", [])]


@safe_tool
async def query_van_dataset(dataset_id: str, limit: int = 10,
                             where: str | None = None,
                             order: str | None = None) -> dict:
    """Query rows from a Vancouver dataset via Opendatasoft ODSQL.

    dataset_id: from search_van_datasets.
    where: ODSQL WHERE clause (e.g. 'year >= 2023').
    order: ODSQL ORDER BY clause (e.g. 'modified desc').
    """
    params = {"limit": limit}
    if where:
        params["where"] = where
    if order:
        params["order_by"] = order
    d = await _get(f"/catalog/datasets/{dataset_id}/records", params)
    return {
        "dataset_id": dataset_id,
        "total_count": d.get("total_count"),
        "records": [rec.get("record", {}).get("fields", rec) for rec in d.get("results", [])],
    }


@safe_tool
async def get_van_stats() -> dict:
    """Portal-wide counts."""
    d = await _get("/catalog/datasets", {"limit": 0})
    return {
        "total_datasets": d.get("total_count"),
        "portal": PORTAL_URL,
    }


if __name__ == "__main__":
    mcp.run()
