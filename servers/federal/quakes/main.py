"""Canadian earthquakes MCP server.

Wraps the USGS Earthquake Hazards Program feeds (which include all
earthquakes tracked by their global + Canadian seismic partners). Filters
optionally to Canada or a given radius around a lat/lon. No auth.

USGS is the authoritative real-time earthquake data source for North
America — Canadian earthquakes are reported through their feed via the
Canadian Hazards Information Service (NRCan) partnership.
"""

from __future__ import annotations

import functools
import math
import time

import httpx
from mcp.server.fastmcp import FastMCP

FEEDS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary"
TIMEOUT = 20.0
UA = {"User-Agent": "quakes-canada-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("quakes-canada")

# Canada bbox: lat 41.7 (US border) - 83.1, lon -141 (Yukon) - -52 (NL)
CANADA_BBOX = (41.7, -141.0, 83.1, -52.0)

_CACHE: dict = {}
_CACHE_TTL = 300  # 5 min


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


async def _feed(kind: str) -> list[dict]:
    """kind: 'all_hour', 'all_day', 'all_week', 'all_month' or with M threshold
    prefixes '1.0_day', '2.5_day', '4.5_day', 'significant_day', etc."""
    now = time.time()
    if kind in _CACHE and now - _CACHE[kind]["fetched"] < _CACHE_TTL:
        return _CACHE[kind]["features"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{FEEDS}/{kind}.geojson")
        r.raise_for_status()
    feats = r.json().get("features", [])
    _CACHE[kind] = {"features": feats, "fetched": now}
    return feats


def _in_bbox(lat: float, lon: float, bbox: tuple[float, float, float, float]) -> bool:
    s, w, n, e = bbox
    return s <= lat <= n and w <= lon <= e


def _haversine_km(a_lat: float, a_lon: float, b_lat: float, b_lon: float) -> float:
    R = 6371.0
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp = math.radians(b_lat - a_lat)
    dl = math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def _summarise(f: dict) -> dict:
    p = f.get("properties", {})
    lon, lat, depth = f.get("geometry", {}).get("coordinates", [None, None, None])
    return {
        "id": f.get("id"),
        "magnitude": p.get("mag"),
        "place": p.get("place"),
        "time_ms": p.get("time"),
        "depth_km": depth,
        "lat": lat,
        "lon": lon,
        "url": p.get("url"),
        "significance": p.get("sig"),
        "type": p.get("type"),
    }


# ── Tools ────────────────────────────────────────────────────────────────

@safe_tool
async def list_canadian_earthquakes(period: str = "week",
                                     min_magnitude: float = 1.0,
                                     limit: int = 30) -> list[dict]:
    """List recent earthquakes with epicenters inside Canada's bbox.

    period: 'hour', 'day', 'week', or 'month'.
    min_magnitude: filter out smaller quakes.
    """
    kind = f"all_{period}"
    feats = await _feed(kind)
    out = []
    for f in feats:
        lon, lat, *_ = f.get("geometry", {}).get("coordinates", [None, None])
        mag = f.get("properties", {}).get("mag") or 0
        if lat is None or lon is None:
            continue
        if not _in_bbox(lat, lon, CANADA_BBOX):
            continue
        if mag < min_magnitude:
            continue
        out.append(_summarise(f))
        if len(out) >= limit:
            break
    return out


@safe_tool
async def list_significant_earthquakes(period: str = "week", limit: int = 20) -> list[dict]:
    """USGS's own 'significant events' feed (magnitude + damage-weighted).

    Returns global significant quakes; Canadian ones flagged in results.
    """
    feats = await _feed(f"significant_{period}")
    return [_summarise(f) | {
        "in_canada_bbox": _in_bbox(
            f.get("geometry", {}).get("coordinates", [0, 0, 0])[1],
            f.get("geometry", {}).get("coordinates", [0, 0, 0])[0],
            CANADA_BBOX)
    } for f in feats[:limit]]


@safe_tool
async def earthquakes_near(lat: float, lon: float, radius_km: float = 100,
                            period: str = "week", limit: int = 30) -> list[dict]:
    """Earthquakes within radius_km of a lat/lon point.

    Returns entries sorted by distance from the query point.
    """
    feats = await _feed(f"all_{period}")
    out = []
    for f in feats:
        c = f.get("geometry", {}).get("coordinates")
        if not c or len(c) < 2:
            continue
        f_lon, f_lat = c[0], c[1]
        d = _haversine_km(lat, lon, f_lat, f_lon)
        if d <= radius_km:
            out.append(_summarise(f) | {"distance_km": round(d, 1)})
    out.sort(key=lambda x: x["distance_km"])
    return out[:limit]


@safe_tool
async def get_earthquake_stats(period: str = "week") -> dict:
    """Summary counts by magnitude band for a period.

    period: 'hour', 'day', 'week', or 'month'.
    """
    feats = await _feed(f"all_{period}")
    canadian = [f for f in feats if _in_bbox(
        f.get("geometry", {}).get("coordinates", [0, 0])[1],
        f.get("geometry", {}).get("coordinates", [0, 0])[0],
        CANADA_BBOX)]
    def bucket(features, low, high):
        return sum(1 for f in features if low <= (f.get("properties", {}).get("mag") or 0) < high)
    return {
        "period": period,
        "global_count": len(feats),
        "canada_count": len(canadian),
        "canada_by_magnitude": {
            "<1.0":   bucket(canadian, 0, 1),
            "1.0-2.5": bucket(canadian, 1, 2.5),
            "2.5-4.5": bucket(canadian, 2.5, 4.5),
            "4.5-6.0": bucket(canadian, 4.5, 6),
            "6.0+":    bucket(canadian, 6, 100),
        },
    }


if __name__ == "__main__":
    mcp.run()
