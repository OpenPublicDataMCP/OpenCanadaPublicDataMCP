"""Canadian place-name & geocoding MCP server.

Wraps two NRCan / GeoGratis endpoints:
  - /services/geolocation/en/locate  — free-text place-name search
    that returns lat/lon + bbox + admin context inline.
  - /services/geoname/en/geonames    — GeoNames feed for structured
    lookups by Geographical Name (GN) code.

Analogous to Norway's Kartverket/GeoNorge and UK postcodes.io — but for
Canadian geographic names (cities, lakes, rivers, mountains, features,
NTS grid squares).
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE_LOCATE = "https://geogratis.gc.ca/services/geolocation/en/locate"
BASE_GEONAME = "https://geogratis.gc.ca/services/geoname/en/geonames.json"
TIMEOUT = 20.0
UA = {"User-Agent": "geonames-canada-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("geonames-canada")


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


async def _get_json(url: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url, params=params or {})
        r.raise_for_status()
    return r.json()


@safe_tool
async def locate(query: str, limit: int = 15) -> list[dict]:
    """Free-text place-name lookup — returns lat/lon + bbox + full title.

    query: e.g. 'Montreal', 'Lac Saint-Jean', 'Mount Logan', 'Elizabeth Metro Toronto'.
    """
    d = await _get_json(BASE_LOCATE, {"q": query})
    if not isinstance(d, list):
        return []
    out = []
    for it in d[:limit]:
        geom = it.get("geometry") or {}
        coords = geom.get("coordinates") or []
        bbox = it.get("bbox") or [None, None, None, None]
        out.append({
            "title": it.get("title"),
            "type": (it.get("type") or "").split(".")[-1],
            "lon": coords[0] if len(coords) >= 2 else None,
            "lat": coords[1] if len(coords) >= 2 else None,
            "bbox_min_lon": bbox[0],
            "bbox_min_lat": bbox[1],
            "bbox_max_lon": bbox[2],
            "bbox_max_lat": bbox[3],
        })
    return out


@safe_tool
async def search_geonames(query: str, limit: int = 15) -> list[dict]:
    """Search the official Canadian Geographical Names DB.

    Returns place-name records with GN code + generic type + province.
    Feed the `id` back into get_geoname_detail() for full record.
    """
    d = await _get_json(BASE_GEONAME, {"q": query, "num": limit})
    out = []
    for it in d.get("items", []):
        links = it.get("links") or {}
        out.append({
            "id": it.get("id"),
            "name": it.get("name"),
            "generic": ((links.get("generic") or {}).get("href") or "").split("/")[-1],
            "province": ((links.get("province") or {}).get("href") or "").split("/")[-1],
            "status": ((links.get("status") or {}).get("href") or "").split("/")[-1],
        })
    return out


@safe_tool
async def get_geoname_detail(gn_id: str) -> dict:
    """Fetch full record for one Canadian Geographical Name by ID."""
    d = await _get_json(f"https://geogratis.gc.ca/services/geoname/en/geonames/{gn_id}.json")
    return {
        "id": d.get("id"),
        "name": d.get("name"),
        "geometry": d.get("geometry"),
        "created": d.get("created"),
        "modified": d.get("modified"),
        "provider": ((d.get("links") or {}).get("provider") or {}).get("href"),
        "generic": ((d.get("links") or {}).get("generic") or {}).get("href"),
        "province": ((d.get("links") or {}).get("province") or {}).get("href"),
    }


@safe_tool
async def find_nearest_geoname(latitude: float, longitude: float,
                                  radius_km: float = 20,
                                  limit: int = 15) -> list[dict]:
    """Discover named places within a radius of a lat/lon point.

    latitude/longitude: WGS84 decimal degrees. radius_km caps the box side.
    """
    # bbox: [W, S, E, N]
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(0.1, abs(0.0175 * latitude) or 1))
    box = f"{longitude - dlon},{latitude - dlat},{longitude + dlon},{latitude + dlat}"
    d = await _get_json(BASE_GEONAME, {"bbox": box, "num": limit})
    out = []
    for it in d.get("items", []):
        links = it.get("links") or {}
        out.append({
            "id": it.get("id"),
            "name": it.get("name"),
            "generic": ((links.get("generic") or {}).get("href") or "").split("/")[-1],
            "province": ((links.get("province") or {}).get("href") or "").split("/")[-1],
        })
    return out


@safe_tool
async def get_geonames_stats() -> dict:
    """Portal metadata."""
    return {
        "portal_locate": BASE_LOCATE,
        "portal_geonames": BASE_GEONAME,
        "note": "Canadian Geographical Names Database + NRCan Geolocation locate service. No auth.",
    }


if __name__ == "__main__":
    mcp.run()
