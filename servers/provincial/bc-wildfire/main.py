"""BC Wildfire Service — current fires MCP server.

Wraps the BC Government WFS layer that powers wildfire situation
reporting: WHSE_LAND_AND_NATURAL_RESOURCE.PROT_CURRENT_FIRE_PNTS_SP.

Current season's fires: number, size, status (Active/Under Control/
Being Held/Out), cause, geographic description, ignition date.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://openmaps.gov.bc.ca/geo/pub/WHSE_LAND_AND_NATURAL_RESOURCE.PROT_CURRENT_FIRE_PNTS_SP/ows"
TIMEOUT = 30.0
UA = {"User-Agent": "bc-wildfire-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("bc-wildfire")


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


async def _get_features(cql: str | None = None, count: int = 50) -> list[dict]:
    params = {
        "service": "WFS",
        "version": "2.0.0",
        "request": "GetFeature",
        "typeNames": "pub:WHSE_LAND_AND_NATURAL_RESOURCE.PROT_CURRENT_FIRE_PNTS_SP",
        "outputFormat": "application/json",
        "count": count,
    }
    if cql:
        params["CQL_FILTER"] = cql
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("features", [])


def _proj(f: dict) -> dict:
    p = f.get("properties") or {}
    return {
        "fire_number": p.get("FIRE_NUMBER"),
        "fire_year": p.get("FIRE_YEAR"),
        "status": p.get("FIRE_STATUS"),
        "cause": p.get("FIRE_CAUSE"),
        "size_ha": p.get("CURRENT_SIZE"),
        "geographic_description": p.get("GEOGRAPHIC_DESCRIPTION"),
        "ignition_date": p.get("IGNITION_DATE"),
        "fire_out_date": p.get("FIRE_OUT_DATE"),
        "latitude": p.get("LATITUDE"),
        "longitude": p.get("LONGITUDE"),
        "of_note": p.get("FIRE_OF_NOTE_IND") == "Y",
        "situation_url": p.get("FIRE_URL"),
    }


@safe_tool
async def get_active_wildfires(limit: int = 30) -> list[dict]:
    """Fires currently active (not Out) in BC this season."""
    fs = await _get_features("FIRE_STATUS <> 'Out'", limit)
    return [_proj(f) for f in fs]


@safe_tool
async def get_wildfires_of_note(limit: int = 30) -> list[dict]:
    """Fires officially flagged 'of note' by BC Wildfire Service —
    the ones that get press-release attention."""
    fs = await _get_features("FIRE_OF_NOTE_IND = 'Y'", limit)
    return [_proj(f) for f in fs]


@safe_tool
async def get_largest_wildfires(limit: int = 10) -> list[dict]:
    """Largest current-season fires by size, active or out."""
    fs = await _get_features("CURRENT_SIZE > 100", limit)
    fs.sort(key=lambda f: -(f.get("properties", {}).get("CURRENT_SIZE") or 0))
    return [_proj(f) for f in fs[:limit]]


@safe_tool
async def search_wildfires(query: str, limit: int = 20) -> list[dict]:
    """Search fires by number or geographic description substring."""
    q = query.upper().replace("'", "''")
    fs = await _get_features(f"GEOGRAPHIC_DESCRIPTION LIKE '%{q}%' "
                              f"OR FIRE_NUMBER LIKE '%{q}%'", limit)
    return [_proj(f) for f in fs]


@safe_tool
async def get_wildfire_stats() -> dict:
    """Portal-level counts."""
    all_fires = await _get_features(None, 1000)
    active = sum(1 for f in all_fires
                    if (f.get("properties") or {}).get("FIRE_STATUS") != "Out")
    return {
        "portal": "https://wildfiresituation.nrs.gov.bc.ca",
        "total_fires_this_season": len(all_fires),
        "active_now": active,
    }


if __name__ == "__main__":
    mcp.run()
