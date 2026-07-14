"""Canadian city transit predictions MCP server (NextBus / UmoIQ).

Wraps the free NextBus / UmoIQ JSON feed for Toronto TTC, Vancouver
TransLink, and Calgary Transit. No auth. Real-time bus + streetcar
predictions per stop.

Also usable: route lists, route paths, agency info.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://retro.umoiq.com/service/publicJSONFeed"
TIMEOUT = 15.0
UA = {"User-Agent": "can-transit-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("can-transit")

AGENCIES = {
    "toronto":   "ttc",
    "vancouver": "vancouver",
    "calgary":   "calgary",
}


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


async def _get(params: dict):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json()


def _agency(city: str) -> str | None:
    return AGENCIES.get(city.strip().lower())


@safe_tool
async def list_transit_cities() -> list[str]:
    """Canadian cities covered by this server."""
    return list(AGENCIES.keys())


@safe_tool
async def list_routes(city: str) -> list[dict]:
    """List transit routes for a city.

    city: 'toronto', 'vancouver', or 'calgary'.
    """
    a = _agency(city)
    if not a:
        return [{"error": f"unknown city '{city}'; known: {list(AGENCIES)}"}]
    d = await _get({"command": "routeList", "a": a})
    return [{"tag": r.get("tag"), "title": r.get("title")}
            for r in d.get("route", [])]


@safe_tool
async def get_route_stops(city: str, route_tag: str) -> dict:
    """Stops + direction metadata for a specific route in a city.

    route_tag: from list_routes (e.g. '501' for TTC 501 Queen streetcar).
    """
    a = _agency(city)
    if not a:
        return {"error": f"unknown city '{city}'"}
    d = await _get({"command": "routeConfig", "a": a, "r": route_tag})
    route = d.get("route", {})
    return {
        "tag": route.get("tag"),
        "title": route.get("title"),
        "color": route.get("color"),
        "num_stops": len(route.get("stop") or []),
        "directions": [{
            "tag": dr.get("tag"),
            "title": dr.get("title"),
            "num_stops": len(dr.get("stop") or []),
        } for dr in (route.get("direction") or [])] if isinstance(route.get("direction"), list) else [],
        "sample_stops": [{
            "tag": s.get("tag"),
            "title": s.get("title"),
            "stopId": s.get("stopId"),
        } for s in (route.get("stop") or [])[:5]],
    }


@safe_tool
async def get_predictions_for_stop(city: str, stop_id: str) -> list[dict]:
    """Real-time predictions (next arrivals) for a stop across all routes.

    stop_id: numeric stop id (e.g. TTC 5203, Vancouver 51001).
    """
    a = _agency(city)
    if not a:
        return [{"error": f"unknown city '{city}'"}]
    d = await _get({"command": "predictions", "a": a, "stopId": stop_id})
    preds = d.get("predictions")
    if isinstance(preds, dict):
        preds = [preds]
    if not isinstance(preds, list):
        return []
    out = []
    for group in preds:
        route_title = group.get("routeTitle")
        for direction in (group.get("direction") or []) if isinstance(group.get("direction"), list) \
                          else [group.get("direction")] if group.get("direction") else []:
            for p in (direction.get("prediction") or []) if isinstance(direction.get("prediction"), list) \
                     else [direction.get("prediction")] if direction.get("prediction") else []:
                out.append({
                    "route": route_title,
                    "direction": direction.get("title"),
                    "minutes_until": p.get("minutes"),
                    "seconds_until": p.get("seconds"),
                    "vehicle_id": p.get("vehicle"),
                    "is_departure": p.get("isDeparture"),
                })
    return out


@safe_tool
async def get_all_vehicles(city: str, route_tag: str | None = None) -> list[dict]:
    """Live vehicle positions (lat/lon + heading) for a city + optional route filter."""
    a = _agency(city)
    if not a:
        return [{"error": f"unknown city '{city}'"}]
    params = {"command": "vehicleLocations", "a": a, "t": "0"}
    if route_tag:
        params["r"] = route_tag
    d = await _get(params)
    vs = d.get("vehicle")
    if isinstance(vs, dict):
        vs = [vs]
    if not isinstance(vs, list):
        return []
    return [{
        "vehicle_id": v.get("id"),
        "route_tag": v.get("routeTag"),
        "direction_tag": v.get("dirTag"),
        "lat": v.get("lat"),
        "lon": v.get("lon"),
        "heading_deg": v.get("heading"),
        "speed_kmh": v.get("speedKmHr"),
        "seconds_since_report": v.get("secsSinceReport"),
    } for v in vs]


if __name__ == "__main__":
    mcp.run()
