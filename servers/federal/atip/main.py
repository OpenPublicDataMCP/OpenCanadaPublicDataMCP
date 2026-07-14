"""Completed Access to Information Request Summaries MCP server.

Wraps the Proactive Disclosure ATIP-summaries CKAN datastore at
open.canada.ca — 201k+ summaries of completed ATIP requests across
every federal department, month by month. Useful for journalism,
lobbying research, transparency work, and figuring out what topics
have already been requested (so you don't duplicate).
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/en/api/action/datastore_search"
RESOURCE_ID = "19383ca2-b01a-487d-88f7-e1ffbc7d39c2"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-atip-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-atip")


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


async def _get(params: dict) -> dict:
    params = {"resource_id": RESOURCE_ID, **params}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("result", {})


def _proj(r: dict) -> dict:
    return {
        "request_number": r.get("request_number"),
        "year": r.get("year"),
        "month": r.get("month"),
        "summary_en": r.get("summary_en"),
        "disposition": r.get("disposition"),
        "pages_disclosed": r.get("pages"),
        "department": r.get("owner_org_title"),
    }


@safe_tool
async def get_recent_atip_summaries(limit: int = 20) -> list[dict]:
    """Most recent ATIP summaries (sorted year desc, then month desc)."""
    d = await _get({"limit": limit, "sort": "year desc, month desc"})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_atip_by_department(department_title: str, limit: int = 20) -> list[dict]:
    """ATIP summaries for one department.

    department_title: exact owner_org_title.
    """
    d = await _get({
        "filters": '{"owner_org_title":"' + department_title.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "year desc, month desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_atip_by_year(year: int, month: int | None = None,
                             limit: int = 20) -> list[dict]:
    """ATIP summaries filtered to a year (and optional month)."""
    filt: dict = {"year": year}
    if month:
        filt["month"] = month
    import json
    d = await _get({
        "filters": json.dumps(filt),
        "limit": limit,
        "sort": "month desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_atip_stats() -> dict:
    """Overview counts."""
    d = await _get({"limit": 0})
    return {"portal": "https://open.canada.ca/data/",
            "total_summaries": d.get("total"),
            "resource_id": RESOURCE_ID}


if __name__ == "__main__":
    mcp.run()
