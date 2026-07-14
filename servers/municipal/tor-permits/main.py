"""Toronto building permits + development applications MCP server.

Wraps Toronto CKAN datastores:
  - Building Permits (Active)  — ~212k currently active permits
  - Development Applications   — rezoning + site plan + minor variance apps

Great for urban research: track new construction, teardown/rebuild
patterns, upzoning proposals in one neighbourhood.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search"
PERMITS_ID = "6d0229af-bc54-46de-9c2b-26759b01dd05"
DEV_APPS_ID = "8907d8ed-c515-4ce9-b674-9f8c6eefcf0d"
TIMEOUT = 30.0
UA = {"User-Agent": "tor-permits-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("tor-permits")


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


async def _get(resource_id: str, params: dict) -> dict:
    params = {"resource_id": resource_id, **params}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("result", {})


def _permit(r: dict) -> dict:
    return {
        "permit": r.get("PERMIT_NUM"),
        "permit_type": r.get("PERMIT_TYPE"),
        "structure_type": r.get("STRUCTURE_TYPE"),
        "work": r.get("WORK"),
        "address": " ".join(x for x in [r.get("STREET_NUM"), r.get("STREET_NAME"),
                                          r.get("STREET_TYPE")] if x).strip(),
        "postal": r.get("POSTAL"),
        "ward_grid": r.get("WARD_GRID"),
        "application_date": r.get("APPLICATION_DATE"),
        "issued_date": r.get("ISSUED_DATE"),
        "status": r.get("STATUS"),
        "description": (r.get("DESCRIPTION") or "")[:400],
        "current_use": r.get("CURRENT_USE"),
        "proposed_use": r.get("PROPOSED_USE"),
        "dwelling_units_created": r.get("DWELLING_UNITS_CREATED"),
        "dwelling_units_lost": r.get("DWELLING_UNITS_LOST"),
        "builder": r.get("BUILDER_NAME"),
    }


def _dev_app(r: dict) -> dict:
    return {
        "app_number": r.get("APPLICATION_NUMBER"),
        "app_type": r.get("APPLICATION_TYPE"),
        "status": r.get("STATUS"),
        "address": r.get("ADDRESS"),
        "postal": r.get("POSTAL"),
        "ward": r.get("WARD"),
        "description": (r.get("DESCRIPTION") or "")[:400],
        "date_submitted": r.get("SUBMITTED_DATE"),
    }


@safe_tool
async def search_permits(query: str, limit: int = 20) -> list[dict]:
    """Full-text search across active building permits.

    query: street name, description, builder, permit number substring.
    """
    d = await _get(PERMITS_ID, {"q": query, "limit": limit})
    return [_permit(r) for r in d.get("records", [])]


@safe_tool
async def get_permits_by_postal(postal_prefix: str, limit: int = 20) -> list[dict]:
    """Active permits by 3-character postal FSA.

    postal_prefix: e.g. 'M5V', 'M4A'.
    """
    d = await _get(PERMITS_ID, {
        "filters": '{"POSTAL":"' + postal_prefix.strip().upper() + '"}',
        "limit": limit,
    })
    return [_permit(r) for r in d.get("records", [])]


@safe_tool
async def get_recent_permits(limit: int = 20) -> list[dict]:
    """Most recently filed active permits."""
    d = await _get(PERMITS_ID, {"limit": limit, "sort": "APPLICATION_DATE desc"})
    return [_permit(r) for r in d.get("records", [])]


@safe_tool
async def search_dev_applications(query: str, limit: int = 20) -> list[dict]:
    """Full-text search of Development Applications (rezoning, OPA, site plan,
    minor variance)."""
    d = await _get(DEV_APPS_ID, {"q": query, "limit": limit})
    return [_dev_app(r) for r in d.get("records", [])]


@safe_tool
async def get_permits_stats() -> dict:
    """Overview counts."""
    p = await _get(PERMITS_ID, {"limit": 0})
    da = await _get(DEV_APPS_ID, {"limit": 0})
    return {"portal": "https://open.toronto.ca",
            "active_building_permits": p.get("total"),
            "development_applications": da.get("total")}


if __name__ == "__main__":
    mcp.run()
