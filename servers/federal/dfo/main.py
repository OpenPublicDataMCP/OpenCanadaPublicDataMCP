"""DFO (Fisheries and Oceans Canada) Open GIS MCP server.

Wraps the ArcGIS REST endpoint at
egisp.dfo-mpo.gc.ca/arcgis/rest/services/open_data_donnees_ouvertes/
— 737 published services covering fish biodiversity, aquaculture,
marine mammals, shipping, oceanography, seals, whales, currents,
aerial surveys, and hundreds of other DFO-managed datasets.
"""

from __future__ import annotations

import functools
import time

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://egisp.dfo-mpo.gc.ca/arcgis/rest/services/open_data_donnees_ouvertes"
TIMEOUT = 30.0
UA = {"User-Agent": "dfo-gis-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("dfo-gis")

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


@safe_tool
async def search_dfo_services(query: str, limit: int = 20) -> list[dict]:
    """Search DFO's 737 published GIS services by name substring.

    Returns service name + type ('MapServer' / 'FeatureServer'). Feed one
    of these names into `describe_dfo_service` or `query_dfo_layer` next.
    """
    svcs = await _service_list()
    q = query.strip().lower()
    out = []
    for s in svcs:
        n = s.get("name") or ""
        if q in n.lower():
            out.append({"name": n, "type": s.get("type"),
                        "url": f"{BASE}/{n.split('/')[-1]}/{s.get('type')}"})
            if len(out) >= limit:
                break
    return out


@safe_tool
async def describe_dfo_service(service_name: str) -> dict:
    """Describe a DFO service — its layers, their names, and geometry types.

    service_name: use the last path segment from search_dfo_services
      (e.g. 'fish_biodiversity_database').
    """
    url = f"{BASE}/{service_name}/MapServer"
    d = await _get(url)
    return {
        "name": service_name,
        "description": (d.get("description") or "")[:800],
        "layers": [{
            "id": l.get("id"),
            "name": l.get("name"),
            "geometry_type": l.get("geometryType"),
            "min_scale": l.get("minScale"),
            "max_scale": l.get("maxScale"),
        } for l in (d.get("layers") or [])],
    }


@safe_tool
async def get_layer_fields(service_name: str, layer_id: int = 0) -> list[dict]:
    """Field/column definitions for a specific layer inside a DFO service."""
    url = f"{BASE}/{service_name}/MapServer/{layer_id}"
    d = await _get(url)
    return [{
        "name": f.get("name"),
        "type": f.get("type"),
        "alias": f.get("alias"),
    } for f in (d.get("fields") or []) if f.get("name") not in ("Shape",)]


@safe_tool
async def query_dfo_layer(service_name: str, layer_id: int = 0,
                            where: str = "1=1", out_fields: str = "*",
                            limit: int = 20) -> dict:
    """Query features from a DFO layer with a SQL-like WHERE clause.

    where: e.g. "Species = 'Rainbow trout'" or "Number_Captured > 10".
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
async def count_dfo_features(service_name: str, layer_id: int = 0,
                               where: str = "1=1") -> dict:
    """Count features matching a query without downloading them."""
    url = f"{BASE}/{service_name}/MapServer/{layer_id}/query"
    d = await _get(url, {"where": where, "returnCountOnly": "true"})
    return {"service": service_name, "layer_id": layer_id,
            "where": where, "count": d.get("count")}


@safe_tool
async def get_dfo_stats() -> dict:
    """Portal-wide count of DFO published services."""
    svcs = await _service_list()
    return {
        "total_services": len(svcs),
        "portal": BASE,
    }


if __name__ == "__main__":
    mcp.run()
