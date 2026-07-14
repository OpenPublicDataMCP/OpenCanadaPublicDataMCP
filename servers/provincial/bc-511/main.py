"""DriveBC traveller info MCP server.

Wraps drivebc.ca public JSON endpoints:
  - /api/events    — active road events (~240 typical)
  - /api/webcams   — highway camera feed metadata
"""

from __future__ import annotations

import functools
import time
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://www.drivebc.ca/api"
TIMEOUT = 20.0
UA = {"User-Agent": "bc-511-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)",
        "Accept": "application/json"}

mcp = FastMCP("bc-511")

_CACHE: dict = {}
_CACHE_TTL = 120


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


async def _load(endpoint: str) -> Any:
    now = time.time()
    if endpoint in _CACHE and now - _CACHE[endpoint]["at"] < _CACHE_TTL:
        return _CACHE[endpoint]["data"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{BASE}/{endpoint}")
        r.raise_for_status()
    d = r.json()
    _CACHE[endpoint] = {"data": d, "at": now}
    return d


def _road_match(rec: dict, road_query: str) -> bool:
    q = road_query.strip().lower()
    for k in ("route_display", "location_description", "description"):
        if q in (rec.get(k) or "").lower():
            return True
    return False


@safe_tool
async def get_road_events(road: str | None = None, severity: str | None = None,
                            limit: int = 30) -> list[dict]:
    """DriveBC road events (incidents, construction, weather, closures).

    road: optional highway substring, e.g. '99', '97', 'Coquihalla', 'Sea to Sky'.
    severity: 'MAJOR' | 'MINOR' | 'CLOSURE' — filter to one severity level.
    """
    d = await _load("events")
    if not isinstance(d, list):
        return []
    out = d
    if road:
        out = [r for r in out if _road_match(r, road)]
    if severity:
        sev = severity.strip().upper()
        out = [r for r in out if (r.get("severity") or "").upper() == sev]
    return [{
        "id": r.get("id"),
        "event_type": r.get("event_type"),
        "sub_type": r.get("event_sub_type"),
        "severity": r.get("severity"),
        "direction": r.get("direction_display"),
        "route": r.get("route_display"),
        "location": r.get("location_description"),
        "description": r.get("optimized_description") or r.get("description"),
    } for r in out[:limit]]


@safe_tool
async def get_closures(limit: int = 30) -> list[dict]:
    """Full road closures currently active in British Columbia."""
    return await get_road_events(None, "CLOSURE", limit)  # type: ignore[return-value]


@safe_tool
async def get_highway_cameras(road: str | None = None, limit: int = 30) -> list[dict]:
    """Highway camera feed metadata (URLs to still images).

    road: filter to a highway substring.
    """
    d = await _load("webcams")
    if not isinstance(d, list):
        return []
    if road:
        q = road.strip().lower()
        d = [c for c in d if q in (c.get("caption") or "").lower()
                              or q in (c.get("name") or "").lower()]
    return [{
        "id": c.get("id"),
        "name": c.get("name"),
        "caption": (c.get("caption") or "").replace("&#x", "\\u")[:200],
        "location": c.get("location"),
        "image_url": ("https://www.drivebc.ca" + link_img) if isinstance(link_img := (c.get("links") or {}).get("imageDisplay"), str) else None,
    } for c in d[:limit]]


@safe_tool
async def get_bc511_stats() -> dict:
    """Portal counts."""
    ev = await _load("events")
    cam = await _load("webcams")
    closed = sum(1 for r in ev if isinstance(r, dict)
                                     and (r.get("severity") or "").upper() == "CLOSURE") \
              if isinstance(ev, list) else 0
    return {
        "portal": "https://www.drivebc.ca",
        "active_events": len(ev) if isinstance(ev, list) else 0,
        "closures_active": closed,
        "cameras": len(cam) if isinstance(cam, list) else 0,
    }


if __name__ == "__main__":
    mcp.run()
