"""NRCan (Natural Resources Canada) GIS MCP server.

Wraps the ArcGIS REST portal at maps-cartes.services.geo.ca. ~271
published services covering geology, critical minerals, mines &
producing sites, prospectivity models, wildfire history, glaciers,
solar insolation, ice conditions, and hundreds of geoscience layers.
"""

from __future__ import annotations

import functools
import time

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://maps-cartes.services.geo.ca/server_serveur/rest/services/NRCan"
TIMEOUT = 30.0
UA = {"User-Agent": "nrcan-gis-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("nrcan-gis")

_CACHE: dict = {}
_CACHE_TTL = 3600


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


async def _get(url: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url, params={**(params or {}), "f": "json"})
        r.raise_for_status()
    return r.json()


async def _service_list() -> list[dict]:
    if "svc" in _CACHE and time.time() - _CACHE["svc"]["at"] < _CACHE_TTL:
        return _CACHE["svc"]["data"]
    d = await _get(BASE)
    svcs = d.get("services", [])
    _CACHE["svc"] = {"data": svcs, "at": time.time()}
    return svcs


def _last_seg(name: str) -> str:
    return name.split("/")[-1]


@safe_tool
async def search_nrcan_services(query: str, english_only: bool = True,
                                  limit: int = 20) -> list[dict]:
    """Search NRCan's 271 published GIS services by name substring.

    query: e.g. 'critical_minerals', 'glacier', 'wildfire', 'gold'.
    english_only: filter to '_en' variants (skips '_fr' French duplicates).
    """
    svcs = await _service_list()
    q = query.strip().lower()
    out = []
    for s in svcs:
        n = s.get("name") or ""
        n_low = n.lower()
        if q not in n_low:
            continue
        if english_only and n_low.endswith("_fr"):
            continue
        out.append({
            "name": n,
            "type": s.get("type"),
            "url": f"{BASE}/{_last_seg(n)}/{s.get('type')}",
        })
        if len(out) >= limit:
            break
    return out


@safe_tool
async def describe_nrcan_service(service_name: str) -> dict:
    """Describe an NRCan service — layers, geometry types, description.

    service_name: use the last path segment from search_nrcan_services
      (e.g. 'critical_minerals_en').
    """
    url = f"{BASE}/{service_name}/MapServer"
    d = await _get(url)
    return {
        "name": service_name,
        "description": (d.get("serviceDescription") or "")[:800],
        "layers": [{
            "id": l.get("id"),
            "name": l.get("name"),
            "geometry_type": l.get("geometryType"),
        } for l in (d.get("layers") or [])],
    }


@safe_tool
async def get_nrcan_layer_fields(service_name: str, layer_id: int = 0) -> list[dict]:
    """Field/column definitions for a specific NRCan layer."""
    url = f"{BASE}/{service_name}/MapServer/{layer_id}"
    d = await _get(url)
    return [{
        "name": f.get("name"),
        "type": f.get("type"),
        "alias": f.get("alias"),
    } for f in (d.get("fields") or []) if f.get("name") not in ("Shape",)]


@safe_tool
async def query_nrcan_layer(service_name: str, layer_id: int = 0,
                              where: str = "1=1", out_fields: str = "*",
                              limit: int = 20) -> dict:
    """Query features from an NRCan layer with a SQL-like WHERE clause.

    where: e.g. "ProvincesEN = 'British Columbia'" or "CommoditiesEN LIKE '%Gold%'".
    out_fields: comma-separated field list, or '*' for all.
    """
    url = f"{BASE}/{service_name}/MapServer/{layer_id}/query"
    d = await _get(url, {
        "where": where,
        "outFields": out_fields,
        "returnGeometry": "false",
        "resultRecordCount": limit,
    })
    return {
        "service": service_name,
        "layer_id": layer_id,
        "num_returned": len(d.get("features", []) or []),
        "features": [f.get("attributes", {}) for f in (d.get("features") or [])],
    }


@safe_tool
async def count_nrcan_features(service_name: str, layer_id: int = 0,
                                 where: str = "1=1") -> dict:
    """Count features matching a query without downloading them."""
    url = f"{BASE}/{service_name}/MapServer/{layer_id}/query"
    d = await _get(url, {"where": where, "returnCountOnly": "true"})
    return {"service": service_name, "layer_id": layer_id,
            "where": where, "count": d.get("count")}


@safe_tool
async def get_nrcan_stats() -> dict:
    """Portal-wide summary."""
    svcs = await _service_list()
    en = sum(1 for s in svcs if (s.get("name") or "").lower().endswith("_en"))
    return {"total_services": len(svcs),
            "english_services": en,
            "portal": BASE}


if __name__ == "__main__":
    mcp.run()
