"""Hydro-Québec open data MCP server (Opendatasoft-based).

Wraps donnees.hydroquebec.com via Opendatasoft Explore API v2.1. 26
datasets covering real-time outages, distribution/transport work
calendars, historical consumption, tree-clearing schedule…

Real-time hook: `get_current_outages()` returns every active outage
(location, customers affected, cause, ETA).
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://donnees.hydroquebec.com/api/explore/v2.1"
PORTAL_URL = "https://donnees.hydroquebec.com"
TIMEOUT = 20.0
UA = {"User-Agent": "hydro-qc-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("hydro-qc-opendata")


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
async def search_hq_datasets(query: str, limit: int = 10) -> list[dict]:
    """Full-text search across Hydro-Québec's 26 open datasets."""
    params = {"limit": limit}
    if query:
        params["where"] = f'search("{query}")'
    d = await _get("/catalog/datasets", params)
    return [_summarise(ds) for ds in d.get("results", [])]


@safe_tool
async def get_hq_dataset(dataset_id: str) -> dict:
    """Metadata + field schema for one Hydro-Québec dataset."""
    d = await _get(f"/catalog/datasets/{dataset_id}")
    return _summarise(d) | {
        "description": ((d.get("metas") or {}).get("default") or {}).get("description", "")[:1200],
        "fields": [{"name": f.get("name"), "label": f.get("label"),
                    "type": f.get("type"), "description": f.get("description")}
                    for f in (d.get("fields") or [])],
    }


@safe_tool
async def query_hq_dataset(dataset_id: str, limit: int = 10,
                            where: str | None = None,
                            order: str | None = None) -> dict:
    """Query rows from a Hydro-Québec dataset via Opendatasoft ODSQL.

    where: ODSQL WHERE clause. order: ODSQL ORDER BY clause.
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
async def get_current_outages(limit: int = 20) -> dict:
    """Every currently-active Hydro-Québec outage in Québec.

    Returns a list with location (municipality + region), number of
    customers affected, cause, and estimated restoration time. Empty
    list = no active outages.
    """
    d = await _get("/catalog/datasets/pannes-interruptions/records",
                    {"limit": limit})
    return {
        "total_active_outages": d.get("total_count"),
        "outages": [rec.get("record", {}).get("fields", rec)
                     for rec in d.get("results", [])],
    }


@safe_tool
async def get_hq_stats() -> dict:
    """Portal-wide summary."""
    d = await _get("/catalog/datasets", {"limit": 0})
    return {
        "total_datasets": d.get("total_count"),
        "portal": PORTAL_URL,
    }


if __name__ == "__main__":
    mcp.run()
