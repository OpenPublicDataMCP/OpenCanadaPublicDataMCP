"""Alberta 511 traveller information MCP server.

Wraps the public 511on.ca REST API (Ministry of Transportation Ontario).
No auth. Provides real-time road events, road-surface conditions,
traffic cameras, and ferry status across Alberta provincial highways.
"""

from __future__ import annotations

import functools
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://511.alberta.ca/api/v2/get"
TIMEOUT = 20.0
UA = {"User-Agent": "ab-511-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("ab-511")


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


async def _get(endpoint: str) -> Any:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{BASE}/{endpoint}", params={"format": "json"})
        r.raise_for_status()
    return r.json()


def _road_match(rec: dict, road_query: str) -> bool:
    road_query = road_query.strip().lower()
    for k in ("RoadwayName", "Roadway"):
        v = (rec.get(k) or "").lower()
        if road_query in v:
            return True
    return False


@safe_tool
async def get_road_events(road: str | None = None, limit: int = 30) -> list[dict]:
    """Every active road event (construction, incident, closure) on Alberta provincial highways.

    road: optional filter, e.g. '401', 'QEW', '17'. Case-insensitive substring.
    """
    d = await _get("event")
    if not isinstance(d, list):
        return []
    if road:
        d = [r for r in d if _road_match(r, road)]
    return [{
        "id": r.get("ID"),
        "road": r.get("RoadwayName"),
        "direction": r.get("DirectionOfTravel"),
        "description": r.get("Description"),
        "lanes_affected": r.get("LanesAffected"),
        "start": r.get("StartDate"),
        "planned_end": r.get("PlannedEndDate"),
        "lat": r.get("Latitude"),
        "lon": r.get("Longitude"),
        "organization": r.get("Organization"),
    } for r in d[:limit]]


@safe_tool
async def get_traffic_cameras(road: str | None = None, limit: int = 30) -> list[dict]:
    """MTO traffic camera feed metadata (URLs to still images).

    road: optional highway filter.
    """
    d = await _get("cameras")
    if not isinstance(d, list):
        return []
    if road:
        d = [c for c in d if (road.lower() in (c.get("Roadway") or "").lower())]
    return [{
        "id": c.get("Id"),
        "road": c.get("Roadway"),
        "direction": c.get("Direction"),
        "location": c.get("Location"),
        "lat": c.get("Latitude"),
        "lon": c.get("Longitude"),
        "video_url": c.get("Url"),
    } for c in d[:limit]]


@safe_tool
async def get_511_stats() -> dict:
    """Portal-wide counts across endpoints."""
    ev = await _get("event")
    cam = await _get("cameras")
    return {
        "active_events": len(ev) if isinstance(ev, list) else 0,
        "cameras": len(cam) if isinstance(cam, list) else 0,
        "portal": "https://511.alberta.ca",
    }


if __name__ == "__main__":
    mcp.run()
