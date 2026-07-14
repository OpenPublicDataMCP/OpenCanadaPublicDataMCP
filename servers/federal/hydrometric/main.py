"""Water Office (hydrometric) MCP server — Environment Canada.

Wraps api.weather.gc.ca hydrometric collections:
  - hydrometric-stations       — 8055 gauging stations across Canada
  - hydrometric-realtime       — 5-min water levels + discharge (30-day rolling)
  - hydrometric-daily-mean     — daily mean historical
  - hydrometric-monthly-mean   — monthly mean historical
  - hydrometric-annual-peaks   — annual peaks per station

Useful for: flood monitoring, river-level tracking, drought assessment,
watershed research, cottage/paddling water-level planning.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://api.weather.gc.ca/collections"
TIMEOUT = 30.0
UA = {"User-Agent": "hydrometric-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("hydrometric-canada")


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
        r = await c.get(f"{BASE}{path}", params={**(params or {}), "f": "json"})
        r.raise_for_status()
    return r.json()


# ── Stations ───────────────────────────────────────────────────────────

@safe_tool
async def search_hydrometric_stations(name: str | None = None,
                                       province: str | None = None,
                                       station_number: str | None = None,
                                       real_time_only: bool = False,
                                       limit: int = 20) -> list[dict]:
    """Search Water Office gauging stations.

    name: partial station name (case-insensitive).
    province: 2-letter code (BC, AB, SK, MB, ON, QC, NB, NS, PE, NL, YT, NT, NU).
    station_number: exact Water Survey of Canada station id (e.g. '05AA028').
    real_time_only: True → only stations still reporting to the realtime feed.
    """
    params: dict = {"limit": limit}
    if province:
        params["PROV_TERR_STATE_LOC"] = province.upper()[:2]
    if station_number:
        params["STATION_NUMBER"] = station_number
    if real_time_only:
        params["REAL_TIME"] = "1"
    if name:
        params["q"] = name
    d = await _get("/hydrometric-stations/items", params)
    return [{
        "station_number": f["properties"].get("STATION_NUMBER"),
        "station_name": f["properties"].get("STATION_NAME"),
        "province": f["properties"].get("PROV_TERR_STATE_LOC"),
        "status": f["properties"].get("STATUS_EN"),
        "real_time": bool(f["properties"].get("REAL_TIME")),
        "drainage_area_km2": f["properties"].get("DRAINAGE_AREA_GROSS"),
        "lat": (f.get("geometry") or {}).get("coordinates", [None, None])[1],
        "lon": (f.get("geometry") or {}).get("coordinates", [None, None])[0],
    } for f in d.get("features", [])]


# ── Realtime observations ──────────────────────────────────────────────

@safe_tool
async def get_latest_realtime(station_number: str, limit: int = 5) -> list[dict]:
    """Most recent realtime water-level + discharge observations for a station.

    Returns rows with LEVEL (metres) + DISCHARGE (m3/s) at 5-min intervals.
    station_number: Water Survey station id (e.g. '05AA028').
    """
    d = await _get("/hydrometric-realtime/items", {
        "STATION_NUMBER": station_number,
        "limit": limit,
        "sortby": "-DATETIME",
    })
    return [{
        "datetime_utc": f["properties"].get("DATETIME"),
        "datetime_local": f["properties"].get("DATETIME_LST"),
        "station_number": f["properties"].get("STATION_NUMBER"),
        "station_name": f["properties"].get("STATION_NAME"),
        "level_m": f["properties"].get("LEVEL"),
        "discharge_m3s": f["properties"].get("DISCHARGE"),
    } for f in d.get("features", [])]


@safe_tool
async def get_realtime_range(station_number: str, start: str, end: str,
                              limit: int = 200) -> list[dict]:
    """Realtime series between two ISO timestamps for one station.

    start/end: 'YYYY-MM-DDTHH:MM:SSZ' (e.g. '2026-06-01T00:00:00Z').
    """
    d = await _get("/hydrometric-realtime/items", {
        "STATION_NUMBER": station_number,
        "datetime": f"{start}/{end}",
        "limit": limit,
        "sortby": "DATETIME",
    })
    return [{
        "datetime_utc": f["properties"].get("DATETIME"),
        "level_m": f["properties"].get("LEVEL"),
        "discharge_m3s": f["properties"].get("DISCHARGE"),
    } for f in d.get("features", [])]


# ── Historical ─────────────────────────────────────────────────────────

@safe_tool
async def get_daily_mean(station_number: str, year: int | None = None,
                          limit: int = 30) -> list[dict]:
    """Daily-mean water-level + discharge (historical record).

    year: filter to one year. Records typically go back decades.
    """
    params: dict = {"STATION_NUMBER": station_number, "limit": limit,
                     "sortby": "-DATE"}
    if year:
        params["datetime"] = f"{year}-01-01/{year}-12-31"
    d = await _get("/hydrometric-daily-mean/items", params)
    return [{
        "date": f["properties"].get("DATE"),
        "level_m": f["properties"].get("LEVEL"),
        "discharge_m3s": f["properties"].get("DISCHARGE"),
    } for f in d.get("features", [])]


@safe_tool
async def get_annual_peaks(station_number: str, limit: int = 50) -> list[dict]:
    """Annual peak water-level + discharge for a station (multi-decade record)."""
    d = await _get("/hydrometric-annual-peaks/items", {
        "STATION_NUMBER": station_number,
        "limit": limit,
        "sortby": "-DATA_TYPE_EN",
    })
    return [{
        "year": f["properties"].get("IDENTIFIER"),
        "data_type": f["properties"].get("DATA_TYPE_EN"),
        "peak_value": f["properties"].get("PEAK"),
        "peak_datetime": f["properties"].get("DATE"),
        "units": f["properties"].get("UNITS"),
    } for f in d.get("features", [])]


@safe_tool
async def get_hydrometric_stats() -> dict:
    """Overview counts."""
    stns = await _get("/hydrometric-stations/items", {"limit": 1})
    rt = await _get("/hydrometric-realtime/items", {"limit": 1})
    return {
        "portal": BASE,
        "total_stations": stns.get("numberMatched"),
        "realtime_observations_30d": rt.get("numberMatched"),
    }


if __name__ == "__main__":
    mcp.run()
