"""Toronto TTC delays + private-transportation trip data MCP server.

Wraps four Toronto CKAN datastores:
  - TTC Subway delays (2025+)   — ~40k records
  - TTC Streetcar delays (2025+) — ~21k records
  - TTC Bus delays (2025+)       — ~200k records
  - Private Transportation (Uber/Lyft) aggregated trip data

Great for transit-reliability research, PTC market share, ridership pattern
analysis by ward and community council.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search"

SUBWAY_ID = "6088e14f-e46e-4f5c-9daa-dea1359ad396"
STREETCAR_ID = "7d545629-745c-4fbf-a348-76692bb2772d"
BUS_ID = "c3451ac9-c04a-4645-bd80-0e2a3b7d7199"
PTC_ID = "8c434d44-73d1-4409-b8cf-e556c9ee41d3"

TIMEOUT = 30.0
UA = {"User-Agent": "tor-transit-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("tor-transit")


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


# ── TTC delay projections ─────────────────────────────────────────────

def _delay(r: dict) -> dict:
    return {
        "date": r.get("Date"),
        "time": r.get("Time"),
        "day": r.get("Day"),
        "line_or_route": r.get("Line") or r.get("Route"),
        "station_or_location": r.get("Station") or r.get("Location"),
        "code": r.get("Code"),
        "min_delay": r.get("Min Delay"),
        "min_gap": r.get("Min Gap"),
        "bound": r.get("Bound"),
        "vehicle": r.get("Vehicle"),
    }


@safe_tool
async def get_recent_subway_delays(limit: int = 20) -> list[dict]:
    """Most recent TTC subway delays (2025+)."""
    d = await _get(SUBWAY_ID, {"limit": limit, "sort": "Date desc"})
    return [_delay(r) for r in d.get("records", [])]


@safe_tool
async def get_recent_streetcar_delays(limit: int = 20) -> list[dict]:
    """Most recent TTC streetcar delays (2025+)."""
    d = await _get(STREETCAR_ID, {"limit": limit, "sort": "Date desc"})
    return [_delay(r) for r in d.get("records", [])]


@safe_tool
async def get_recent_bus_delays(limit: int = 20) -> list[dict]:
    """Most recent TTC bus delays (2025+)."""
    d = await _get(BUS_ID, {"limit": limit, "sort": "Date desc"})
    return [_delay(r) for r in d.get("records", [])]


@safe_tool
async def get_delays_by_line(line: str, mode: str = "streetcar",
                               limit: int = 20) -> list[dict]:
    """TTC delays on one specific line / route.

    line: '504 KING', '505', 'Line 1', etc. Case sensitive full match.
    mode: 'subway' | 'streetcar' | 'bus'. Default streetcar.
    """
    resource = {"subway": SUBWAY_ID, "streetcar": STREETCAR_ID, "bus": BUS_ID}.get(
        mode.lower(), STREETCAR_ID)
    d = await _get(resource, {
        "filters": '{"Line":"' + line.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "Date desc",
    })
    return [_delay(r) for r in d.get("records", [])]


# ── Uber/Lyft trip data ───────────────────────────────────────────────

def _ptc(r: dict) -> dict:
    return {
        "date": r.get("dt"),
        "pickup_hour": r.get("pickup_hr"),
        "pickup_municipality": r.get("pickup_municipality"),
        "pickup_ward": r.get("pickup_ward"),
        "dropoff_municipality": r.get("dropoff_municipality"),
        "dropoff_ward": r.get("dropoff_ward"),
        "trips_total": r.get("trips_total"),
        "fare_avg_cad": r.get("fare_avg"),
        "wait_time_avg_min": r.get("waittime_avg"),
        "distance_avg_km": r.get("distance_avg"),
        "duration_avg_min": r.get("duration_avg"),
    }


@safe_tool
async def get_ptc_trips_by_ward(pickup_ward: str, limit: int = 20) -> list[dict]:
    """Uber/Lyft trip volumes by pickup ward.

    pickup_ward: numeric ward or ward name substring.
    """
    d = await _get(PTC_ID, {"q": pickup_ward, "limit": limit,
                              "sort": "dt desc"})
    return [_ptc(r) for r in d.get("records", [])]


@safe_tool
async def get_ptc_recent(limit: int = 20) -> list[dict]:
    """Most recent PTC aggregated trip data."""
    d = await _get(PTC_ID, {"limit": limit, "sort": "dt desc"})
    return [_ptc(r) for r in d.get("records", [])]


@safe_tool
async def get_transit_stats() -> dict:
    """Row counts across the four datastores."""
    s = await _get(SUBWAY_ID, {"limit": 0})
    st = await _get(STREETCAR_ID, {"limit": 0})
    b = await _get(BUS_ID, {"limit": 0})
    p = await _get(PTC_ID, {"limit": 0})
    return {
        "portal": "https://open.toronto.ca",
        "subway_delays": s.get("total"),
        "streetcar_delays": st.get("total"),
        "bus_delays": b.get("total"),
        "ptc_trip_rows": p.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
