"""Canadian airports weather MCP server.

Wraps aviationweather.gov (US NOAA/AWC) for METAR + TAF at Canadian
airports. AWC redistributes NAV Canada + ECCC observations for all
ICAO-coded airports globally — Canadian airports use CY** codes.

Two products:
- METAR: current surface observation (temp, wind, visibility, cloud, pressure)
- TAF: terminal aerodrome forecast (upcoming ~30h)

Common Canadian airports:
- CYYZ Toronto Pearson · CYVR Vancouver · CYUL Montreal Trudeau
- CYYC Calgary · CYEG Edmonton · CYOW Ottawa · CYHZ Halifax
- CYQB Quebec City · CYWG Winnipeg · CYFC Fredericton · CYQR Regina
- CYYT St. John's · CYXE Saskatoon · CYYJ Victoria
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://aviationweather.gov/api/data"
TIMEOUT = 20.0
UA = {"User-Agent": "canairports-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("can-airports")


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
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{BASE}{path}", params=params or {})
        r.raise_for_status()
    return r.json()


@safe_tool
async def get_metar(airport_codes: str) -> list[dict]:
    """Current METAR (surface observation) for one or more Canadian airports.

    airport_codes: comma-separated ICAO codes, e.g. 'CYYZ,CYVR,CYUL'.
    """
    d = await _get("/metar", {"ids": airport_codes.upper(), "format": "json"})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [{
        "airport": r.get("icaoId"),
        "name": r.get("name"),
        "observed_at": r.get("reportTime"),
        "temp_c": r.get("temp"),
        "dewpoint_c": r.get("dewp"),
        "wind_direction_deg": r.get("wdir"),
        "wind_speed_kt": r.get("wspd"),
        "visibility": r.get("visib"),
        "altimeter_hpa": r.get("altim"),
        "sea_level_pressure_hpa": r.get("slp"),
        "cloud_cover": r.get("cover"),
        "flight_category": r.get("fltCat"),
        "raw_metar": r.get("rawOb"),
    } for r in d]


@safe_tool
async def get_taf(airport_codes: str) -> list[dict]:
    """Terminal Aerodrome Forecast (TAF) for one or more Canadian airports.

    Covers ~30 hours ahead.
    """
    d = await _get("/taf", {"ids": airport_codes.upper(), "format": "json"})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [{
        "airport": r.get("icaoId"),
        "issued_at": r.get("issueTime"),
        "valid_from": r.get("validTimeFrom"),
        "valid_to": r.get("validTimeTo"),
        "raw_taf": r.get("rawTAF"),
        "lat": r.get("lat"),
        "lon": r.get("lon"),
        "elevation_m": r.get("elev"),
    } for r in d]


@safe_tool
async def get_canadian_metars(limit: int = 30) -> list[dict]:
    """Get METAR at the most-tracked Canadian airports at once.

    Convenience: hits ~15 major airports coast-to-coast in a single call.
    """
    canadian_hubs = (
        "CYYZ,CYVR,CYUL,CYYC,CYEG,CYOW,CYHZ,CYQB,CYWG,CYFC,"
        "CYQR,CYYT,CYXE,CYYJ,CYXX,CYZF,CYFB"
    )
    return await get_metar(canadian_hubs)


if __name__ == "__main__":
    mcp.run()
