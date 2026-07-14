"""GBIF biodiversity occurrences (Canada) MCP server.

Wraps api.gbif.org, filtered to publishingCountry=CA. Global Biodiversity
Information Facility aggregates species observations from museums,
citizen science (iNaturalist, eBird), research surveys — 219+ million
records covering Canadian territory.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://api.gbif.org/v1"
TIMEOUT = 30.0
UA = {"User-Agent": "gbif-canada-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("gbif-canada")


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
        r = await c.get(f"{BASE}{path}", params=params or {})
        r.raise_for_status()
    return r.json()


def _occ(r: dict) -> dict:
    return {
        "key": r.get("key"),
        "scientific_name": r.get("scientificName"),
        "vernacular_name": r.get("vernacularName"),
        "kingdom": r.get("kingdom"),
        "family": r.get("family"),
        "basis": r.get("basisOfRecord"),
        "event_date": r.get("eventDate"),
        "lat": r.get("decimalLatitude"),
        "lon": r.get("decimalLongitude"),
        "state_province": r.get("stateProvince"),
        "locality": r.get("locality"),
        "dataset_key": r.get("datasetKey"),
        "publisher": r.get("publishingOrgKey"),
    }


@safe_tool
async def search_species_in_canada(species_name: str, limit: int = 20) -> list[dict]:
    """Find occurrence records for a species observed in Canada.

    species_name: scientific or common name (e.g. 'Ursus maritimus', 'polar bear').
    """
    d = await _get("/occurrence/search", {
        "country": "CA",
        "q": species_name,
        "limit": limit,
        "hasCoordinate": "true",
    })
    return [_occ(r) for r in d.get("results", [])]


@safe_tool
async def get_occurrences_by_province(province: str,
                                        kingdom: str | None = None,
                                        limit: int = 20) -> list[dict]:
    """Occurrences within a Canadian province/territory.

    province: full name (e.g. 'Quebec', 'British Columbia', 'Ontario').
    kingdom: filter to 'Animalia', 'Plantae', 'Fungi', etc.
    """
    params: dict = {
        "country": "CA",
        "stateProvince": province,
        "limit": limit,
        "hasCoordinate": "true",
    }
    if kingdom:
        params["kingdom"] = kingdom
    d = await _get("/occurrence/search", params)
    return [_occ(r) for r in d.get("results", [])]


@safe_tool
async def get_occurrences_near(lat: float, lon: float, radius_km: float = 25,
                                 limit: int = 20) -> list[dict]:
    """Occurrences within a bounding box around a point.

    lat/lon: WGS84 decimal degrees. radius_km: half-box width in kilometres.
    """
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(0.1, abs(0.0175 * lat + 1e-6) or 1))
    wkt = (f"POLYGON(({lon - dlon} {lat - dlat},"
           f"{lon + dlon} {lat - dlat},"
           f"{lon + dlon} {lat + dlat},"
           f"{lon - dlon} {lat + dlat},"
           f"{lon - dlon} {lat - dlat}))")
    d = await _get("/occurrence/search", {
        "country": "CA",
        "geometry": wkt,
        "limit": limit,
    })
    return [_occ(r) for r in d.get("results", [])]


@safe_tool
async def count_occurrences(species_name: str | None = None,
                              kingdom: str | None = None,
                              province: str | None = None) -> dict:
    """Return the count matching one filter combo — no records, just the count."""
    params: dict = {"country": "CA", "limit": 0}
    if species_name:
        params["q"] = species_name
    if kingdom:
        params["kingdom"] = kingdom
    if province:
        params["stateProvince"] = province
    d = await _get("/occurrence/search", params)
    return {"count": d.get("count"), "filters": {
        "species_name": species_name, "kingdom": kingdom, "province": province,
    }}


@safe_tool
async def lookup_species(name: str, limit: int = 5) -> list[dict]:
    """Resolve a common or scientific name to GBIF taxa (with taxonKey)."""
    d = await _get("/species/search", {"q": name, "limit": limit})
    return [{
        "key": r.get("key"),
        "scientific_name": r.get("scientificName"),
        "canonical_name": r.get("canonicalName"),
        "rank": r.get("rank"),
        "kingdom": r.get("kingdom"),
        "class": r.get("class"),
        "family": r.get("family"),
        "vernacular_names": [v.get("vernacularName") for v in (r.get("vernacularNames") or [])[:3]],
    } for r in d.get("results", [])]


@safe_tool
async def get_gbif_stats() -> dict:
    """Overview counts for Canada."""
    d = await _get("/occurrence/search", {"country": "CA", "limit": 0})
    return {"portal": BASE, "canada_occurrences": d.get("count")}


if __name__ == "__main__":
    mcp.run()
