"""ECCC Historical Climate MCP server.

Wraps api.weather.gc.ca climate collections. 8570 climate stations,
63M daily records, 590K climate normals. Also LTCE long-term climate
extremes + AHCCD homogenized long-term records.

Useful for: agriculture, historical trend analysis, snow-load studies,
heating/cooling degree days, insurance, journalism.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://api.weather.gc.ca/collections"
TIMEOUT = 30.0
UA = {"User-Agent": "climate-canada-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("climate-canada")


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
async def search_climate_stations(name: str | None = None,
                                    province: str | None = None,
                                    climate_id: str | None = None,
                                    limit: int = 20) -> list[dict]:
    """Search ECCC climate stations.

    name: partial station name (case-insensitive full-text).
    province: 2-letter code (BC, AB, SK, MB, ON, QC, NB, NS, PE, NL, YT, NT, NU).
    climate_id: exact climate ID (e.g. '1066202').
    """
    params: dict = {"limit": limit}
    if province:
        params["PROV_STATE_TERR_CODE"] = province.upper()[:2]
    if climate_id:
        params["CLIMATE_IDENTIFIER"] = climate_id
    if name:
        params["q"] = name
    d = await _get("/climate-stations/items", params)
    return [{
        "station_name": f["properties"].get("STATION_NAME"),
        "climate_id": f["properties"].get("CLIMATE_IDENTIFIER"),
        "province": f["properties"].get("PROV_STATE_TERR_CODE"),
        "first_date": f["properties"].get("FIRST_DATE"),
        "last_date": f["properties"].get("LAST_DATE"),
        "elevation_m": f["properties"].get("ELEVATION"),
    } for f in d.get("features", [])]


# ── Daily records ──────────────────────────────────────────────────────

@safe_tool
async def get_climate_daily(climate_id: str,
                              start_date: str, end_date: str,
                              limit: int = 100) -> list[dict]:
    """Daily climate observations (temp, precip, snow, wind gusts).

    climate_id: 7-digit ECCC climate identifier (e.g. '1066202').
    start_date/end_date: 'YYYY-MM-DD'.
    """
    d = await _get("/climate-daily/items", {
        "CLIMATE_IDENTIFIER": climate_id,
        "datetime": f"{start_date}/{end_date}",
        "limit": limit,
        "sortby": "LOCAL_DATE",
    })
    return [{
        "date": f["properties"].get("LOCAL_DATE"),
        "mean_temp_c": f["properties"].get("MEAN_TEMPERATURE"),
        "min_temp_c": f["properties"].get("MIN_TEMPERATURE"),
        "max_temp_c": f["properties"].get("MAX_TEMPERATURE"),
        "total_precip_mm": f["properties"].get("TOTAL_PRECIPITATION"),
        "total_rain_mm": f["properties"].get("TOTAL_RAIN"),
        "total_snow_cm": f["properties"].get("TOTAL_SNOW"),
        "snow_on_ground_cm": f["properties"].get("SNOW_ON_GROUND"),
        "max_gust_dir_deg": f["properties"].get("DIRECTION_MAX_GUST"),
        "max_gust_kmh": f["properties"].get("SPEED_MAX_GUST"),
        "heating_degree_days": f["properties"].get("HEATING_DEGREE_DAYS"),
        "cooling_degree_days": f["properties"].get("COOLING_DEGREE_DAYS"),
    } for f in d.get("features", [])]


# ── Monthly records ────────────────────────────────────────────────────

@safe_tool
async def get_climate_monthly(climate_id: str, year: int,
                                limit: int = 12) -> list[dict]:
    """Monthly climate summary (12 rows per year, per station)."""
    d = await _get("/climate-monthly/items", {
        "CLIMATE_IDENTIFIER": climate_id,
        "datetime": f"{year}-01-01/{year}-12-31",
        "limit": limit,
        "sortby": "LOCAL_YEAR,LOCAL_MONTH",
    })
    return [{
        "year": f["properties"].get("LOCAL_YEAR"),
        "month": f["properties"].get("LOCAL_MONTH"),
        "mean_temp_c": f["properties"].get("MEAN_TEMPERATURE"),
        "max_temp_c": f["properties"].get("MAX_TEMPERATURE"),
        "min_temp_c": f["properties"].get("MIN_TEMPERATURE"),
        "total_precip_mm": f["properties"].get("TOTAL_PRECIPITATION"),
        "total_snow_cm": f["properties"].get("TOTAL_SNOWFALL"),
        "extreme_max_temp_c": f["properties"].get("EXTREME_MAXIMUM_TEMPERATURE"),
        "extreme_min_temp_c": f["properties"].get("EXTREME_MINIMUM_TEMPERATURE"),
    } for f in d.get("features", [])]


# ── Normals ────────────────────────────────────────────────────────────

@safe_tool
async def get_climate_normals(climate_id: str, limit: int = 100) -> list[dict]:
    """1981-2010 climate normals for a station (temp / precip / wind / snow / heating-degree-days)."""
    d = await _get("/climate-normals/items", {
        "CLIMATE_IDENTIFIER": climate_id,
        "limit": limit,
    })
    return [{
        "value": f["properties"].get("VALUE"),
        "occurrence_count": f["properties"].get("OCCURRENCE_COUNT"),
        "publication_code": f["properties"].get("PUBLICATION_CODE"),
        "normal_id": f["properties"].get("NORMAL_ID"),
        "period_begin": f["properties"].get("PERIOD_BEGIN"),
        "period_end": f["properties"].get("PERIOD_END"),
        "month": f["properties"].get("MONTH"),
    } for f in d.get("features", [])]


# ── Long-Term Climate Extremes (LTCE) ──────────────────────────────────

@safe_tool
async def get_temperature_extremes(virtual_station_id: str, limit: int = 12) -> list[dict]:
    """Long-Term Climate Extremes: extreme min/max temperature per month, per virtual LTCE station.

    virtual_station_id: from search_ltce_stations (5-letter code).
    """
    d = await _get("/ltce-temperature/items", {
        "VIRTUAL_CLIMATE_ID": virtual_station_id,
        "limit": limit,
    })
    return [{
        "month": f["properties"].get("LOCAL_MONTH"),
        "period_begin_year": f["properties"].get("MIN_TEMP_YR"),
        "record_min_temp_c": f["properties"].get("MIN_TEMPERATURE"),
        "record_min_year": f["properties"].get("MIN_TEMP_YR"),
        "record_max_temp_c": f["properties"].get("MAX_TEMPERATURE"),
        "record_max_year": f["properties"].get("MAX_TEMP_YR"),
    } for f in d.get("features", [])]


@safe_tool
async def search_ltce_stations(name: str | None = None, limit: int = 20) -> list[dict]:
    """Search LTCE (Long-Term Climate Extremes) virtual stations."""
    params: dict = {"limit": limit}
    if name:
        params["q"] = name
    d = await _get("/ltce-stations/items", params)
    return [{
        "virtual_station_id": f["properties"].get("VIRTUAL_CLIMATE_ID"),
        "virtual_station_name": f["properties"].get("VIRTUAL_STATION_NAME_E"),
        "province": f["properties"].get("PROVINCE_CODE"),
    } for f in d.get("features", [])]


@safe_tool
async def get_climate_stats() -> dict:
    """Overview counts."""
    stns = await _get("/climate-stations/items", {"limit": 1})
    daily = await _get("/climate-daily/items", {"limit": 1})
    monthly = await _get("/climate-monthly/items", {"limit": 1})
    normals = await _get("/climate-normals/items", {"limit": 1})
    return {
        "portal": BASE,
        "climate_stations": stns.get("numberMatched"),
        "daily_records": daily.get("numberMatched"),
        "monthly_records": monthly.get("numberMatched"),
        "normal_records": normals.get("numberMatched"),
    }


if __name__ == "__main__":
    mcp.run()
