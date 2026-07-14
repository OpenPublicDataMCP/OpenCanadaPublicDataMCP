"""Canadian bike share MCP server (GBFS-based).

Wraps live GBFS (General Bikeshare Feed Specification) endpoints for
Toronto Bike Share (~1,000 stations) and BIXI Montréal (~900 stations).
No auth.

Tools:
- list_bike_share_systems — the supported cities
- get_station_status(city) — every station's current bike + dock counts
- get_station_info(city) — every station's location + capacity metadata
- find_stations_with_bikes(city, min_bikes=1) — filter to stations
    with N or more available bikes
- find_stations_near(city, lat, lon, radius_km) — nearest stations to
    a point
- get_system_alerts(city) — planned service disruptions
"""

from __future__ import annotations

import functools
import math
import time

import httpx
from mcp.server.fastmcp import FastMCP

TIMEOUT = 15.0
UA = {"User-Agent": "can-bikeshare-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

SYSTEMS = {
    "toronto":  "https://tor.publicbikesystem.net/customer/gbfs/v2/gbfs.json",
    "montreal": "https://gbfs.velobixi.com/gbfs/gbfs.json",
}

mcp = FastMCP("can-bikeshare")

_CACHE: dict = {}
_CACHE_TTL = 60  # 1 minute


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


async def _get(url: str):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url)
        r.raise_for_status()
    return r.json()


async def _feed(city: str, feed_name: str):
    key = f"{city}:{feed_name}"
    now = time.time()
    if key in _CACHE and now - _CACHE[key]["at"] < _CACHE_TTL:
        return _CACHE[key]["data"]
    if city not in SYSTEMS:
        return {"error": f"unknown city '{city}'; known: {sorted(SYSTEMS)}"}
    root = await _get(SYSTEMS[city])
    lang = next(iter(root.get("data", {}).keys()), "en")
    feed_url = None
    for feed in root["data"][lang]["feeds"]:
        if feed["name"] == feed_name:
            feed_url = feed["url"]; break
    if not feed_url:
        return {"error": f"no {feed_name} feed for {city}"}
    d = await _get(feed_url)
    _CACHE[key] = {"data": d, "at": now}
    return d


def _hav(lat1, lon1, lat2, lon2):
    R = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(h))


# ── Tools ────────────────────────────────────────────────────────────────

@safe_tool
async def list_bike_share_systems() -> list[str]:
    """List supported Canadian bike share cities."""
    return list(SYSTEMS.keys())


@safe_tool
async def get_station_status(city: str, limit: int = 20) -> list[dict]:
    """Current bike + dock availability per station in a city.

    city: 'toronto' or 'montreal'.
    """
    d = await _feed(city, "station_status")
    if isinstance(d, dict) and "error" in d:
        return [d]
    stations = d.get("data", {}).get("stations", [])
    return [{
        "station_id": s.get("station_id"),
        "bikes_available": s.get("num_bikes_available"),
        "docks_available": s.get("num_docks_available"),
        "is_installed": s.get("is_installed"),
        "is_renting": s.get("is_renting"),
        "is_returning": s.get("is_returning"),
        "last_reported": s.get("last_reported"),
    } for s in stations[:limit]]


@safe_tool
async def get_station_info(city: str, limit: int = 20) -> list[dict]:
    """Station location + capacity metadata for a city."""
    d = await _feed(city, "station_information")
    if isinstance(d, dict) and "error" in d:
        return [d]
    stations = d.get("data", {}).get("stations", [])
    return [{
        "station_id": s.get("station_id"),
        "name": s.get("name"),
        "lat": s.get("lat"),
        "lon": s.get("lon"),
        "capacity": s.get("capacity"),
        "address": s.get("address"),
    } for s in stations[:limit]]


@safe_tool
async def find_stations_with_bikes(city: str, min_bikes: int = 1, limit: int = 30) -> list[dict]:
    """Stations that currently have at least N available bikes."""
    info_feed = await _feed(city, "station_information")
    status_feed = await _feed(city, "station_status")
    if isinstance(info_feed, dict) and "error" in info_feed:
        return [info_feed]
    info_by_id = {s["station_id"]: s for s in info_feed["data"]["stations"]}
    out = []
    for s in status_feed["data"]["stations"]:
        if (s.get("num_bikes_available") or 0) < min_bikes:
            continue
        info = info_by_id.get(s["station_id"], {})
        out.append({
            "station_id": s["station_id"],
            "name": info.get("name"),
            "lat": info.get("lat"),
            "lon": info.get("lon"),
            "bikes_available": s.get("num_bikes_available"),
            "docks_available": s.get("num_docks_available"),
            "capacity": info.get("capacity"),
        })
        if len(out) >= limit:
            break
    return out


@safe_tool
async def find_stations_near(city: str, lat: float, lon: float,
                              radius_km: float = 1.0, limit: int = 15) -> list[dict]:
    """Nearest bike-share stations to a lat/lon, sorted by distance."""
    info = await _feed(city, "station_information")
    status = await _feed(city, "station_status")
    if isinstance(info, dict) and "error" in info:
        return [info]
    status_by_id = {s["station_id"]: s for s in status["data"]["stations"]}
    hits = []
    for s in info["data"]["stations"]:
        if s.get("lat") is None or s.get("lon") is None:
            continue
        d = _hav(lat, lon, s["lat"], s["lon"])
        if d > radius_km:
            continue
        st = status_by_id.get(s["station_id"], {})
        hits.append({
            "name": s.get("name"),
            "distance_km": round(d, 2),
            "bikes_available": st.get("num_bikes_available"),
            "docks_available": st.get("num_docks_available"),
            "capacity": s.get("capacity"),
            "lat": s.get("lat"),
            "lon": s.get("lon"),
        })
    hits.sort(key=lambda x: x["distance_km"])
    return hits[:limit]


if __name__ == "__main__":
    mcp.run()
