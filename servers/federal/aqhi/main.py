"""AQHI (Air Quality Health Index) MCP server — Environment Canada.

Wraps the OGC API-Features endpoints at api.weather.gc.ca:
  - aqhi-stations         — 134 stations across Canada
  - aqhi-observations-realtime — hourly AQHI values
  - aqhi-forecasts-realtime    — max/day AQHI forecast per station

AQHI scale: 1-3 Low risk, 4-6 Moderate, 7-10 High, 10+ Very High.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://api.weather.gc.ca/collections"
TIMEOUT = 20.0
UA = {"User-Agent": "aqhi-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("aqhi-canada")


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


def _risk_bucket(v: float | None) -> str | None:
    if v is None:
        return None
    if v <= 3:
        return "Low"
    if v <= 6:
        return "Moderate"
    if v <= 10:
        return "High"
    return "Very High"


# ── Stations ───────────────────────────────────────────────────────────

@safe_tool
async def search_aqhi_stations(query: str | None = None, province: str | None = None,
                                limit: int = 20) -> list[dict]:
    """Search AQHI stations by location name or province.

    query: partial city / region name (English).
    province: 2-letter code (BC, AB, SK, MB, ON, QC, NB, NS, PE, NL, YT, NT, NU).
    """
    params: dict = {"limit": limit}
    where = []
    if query:
        params["q"] = query
    if province:
        params["eccc_administrative-zone"] = province.lower()[:3]
    d = await _get("/aqhi-stations/items", params)
    return [{
        "location_id": f["properties"].get("location_id"),
        "location_name": f["properties"].get("location_name_en"),
        "zone": f["properties"].get("eccc_administrative-zone_name_en"),
        "lon": f["geometry"]["coordinates"][0],
        "lat": f["geometry"]["coordinates"][1],
    } for f in d.get("features", [])]


@safe_tool
async def list_aqhi_provinces() -> list[dict]:
    """List all AQHI ECCC administrative zones + station counts."""
    d = await _get("/aqhi-stations/items", {"limit": 200})
    counts: dict[str, dict] = {}
    for f in d.get("features", []):
        p = f["properties"]
        z = p.get("eccc_administrative-zone_name_en")
        code = p.get("eccc_administrative-zone")
        if not z:
            continue
        counts.setdefault(z, {"zone": z, "code": code, "count": 0})
        counts[z]["count"] += 1
    return sorted(counts.values(), key=lambda x: -x["count"])


# ── Realtime observations ──────────────────────────────────────────────

@safe_tool
async def get_current_aqhi(location_id: str) -> dict:
    """Latest AQHI observation for one station.

    location_id: 5-letter code (e.g. 'DAFQX' Bathurst NB) from search_aqhi_stations.
    """
    d = await _get("/aqhi-observations-realtime/items",
                    {"location_id": location_id,
                     "limit": 1,
                     "sortby": "-observation_datetime"})
    feats = d.get("features", [])
    if not feats:
        return {"error": f"no observation for {location_id}"}
    p = feats[0]["properties"]
    v = p.get("aqhi")
    return {
        "location_id": p.get("location_id"),
        "location_name": p.get("location_name_en"),
        "observed_at": p.get("observation_datetime"),
        "aqhi": v,
        "risk_level": _risk_bucket(v),
    }


@safe_tool
async def get_aqhi_forecast(location_id: str) -> list[dict]:
    """AQHI forecast values (today + horizon) for one station."""
    d = await _get("/aqhi-forecasts-realtime/items",
                    {"location_id": location_id, "limit": 20,
                     "sortby": "forecast_datetime"})
    out = []
    for f in d.get("features", []):
        p = f["properties"]
        v = p.get("aqhi")
        out.append({
            "forecast_time": p.get("forecast_datetime"),
            "aqhi": v,
            "risk_level": _risk_bucket(v),
        })
    return out


# ── Regional snapshots ─────────────────────────────────────────────────

@safe_tool
async def get_current_aqhi_by_province(province_code: str, limit: int = 15) -> list[dict]:
    """Latest AQHI for every station in one province.

    province_code: 'atl', 'qc', 'ont', 'pnr', 'wnt', 'pyr' (ECCC admin zones),
    or a 2-letter code — will be lowered + trimmed.
    """
    pc = province_code.strip().lower()[:3]
    stations = await _get("/aqhi-stations/items",
                          {"eccc_administrative-zone": pc, "limit": limit})
    out = []
    for stn in stations.get("features", []):
        loc_id = stn["properties"].get("location_id")
        if not loc_id:
            continue
        obs = await _get("/aqhi-observations-realtime/items",
                         {"location_id": loc_id, "limit": 1,
                          "sortby": "-observation_datetime"})
        of = obs.get("features", [])
        aqhi = of[0]["properties"].get("aqhi") if of else None
        out.append({
            "location_id": loc_id,
            "location_name": stn["properties"].get("location_name_en"),
            "aqhi": aqhi,
            "risk_level": _risk_bucket(aqhi),
        })
    return out


@safe_tool
async def get_aqhi_stats() -> dict:
    """Portal-level counts."""
    stns = await _get("/aqhi-stations/items", {"limit": 1})
    obs = await _get("/aqhi-observations-realtime/items", {"limit": 1})
    return {
        "portal": BASE,
        "stations": stns.get("numberMatched"),
        "observations_recent": obs.get("numberMatched"),
    }


if __name__ == "__main__":
    mcp.run()
