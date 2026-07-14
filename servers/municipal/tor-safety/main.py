"""Toronto public safety + environment MCP server.

Wraps three CKAN datastores at Toronto Open Data:
  - Bicycle Thefts             — ~40k reported bike-theft records
  - Traffic Collisions         — ~809k (multi-year) collision counts
  - Beach Water Quality (E.coli) — ~108k samples across Toronto beaches

Bike thefts + collisions come from Toronto Police reporting; beach
quality from Toronto Public Health.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search"
THEFTS_ID = "34e4206d-549e-4957-a0da-093d703a1c62"
COLLISIONS_ID = "4ad77de0-a9e0-4725-95d9-dbce6776d6cf"
BEACH_ID = "8102bd4c-83cd-4354-9788-eecc0c7a09b4"
TIMEOUT = 30.0
UA = {"User-Agent": "tor-safety-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("tor-safety")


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


async def _get(resource_id: str, params: dict) -> dict:
    params = {"resource_id": resource_id, **params}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("result", {})


# ── Bike thefts ────────────────────────────────────────────────────────

def _theft(r: dict) -> dict:
    return {
        "id": r.get("EVENT_UNIQUE_ID"),
        "primary_offence": r.get("PRIMARY_OFFENCE"),
        "occurred_date": r.get("OCC_DATE"),
        "occurred_year": r.get("OCC_YEAR"),
        "occurred_hour": r.get("OCC_HOUR"),
        "report_date": r.get("REPORT_DATE"),
        "division": r.get("DIVISION"),
        "location_type": r.get("LOCATION_TYPE"),
        "premises_type": r.get("PREMISES_TYPE"),
        "bike_make": r.get("BIKE_MAKE"),
        "bike_type": r.get("BIKE_TYPE"),
        "bike_colour": r.get("BIKE_COLOUR"),
        "bike_cost_cad": r.get("BIKE_COST"),
        "status": r.get("STATUS"),
        "lat": r.get("LAT_WGS84"),
        "lon": r.get("LONG_WGS84"),
    }


@safe_tool
async def get_recent_bike_thefts(limit: int = 20) -> list[dict]:
    """Most recent Toronto bike-theft reports."""
    d = await _get(THEFTS_ID, {"limit": limit, "sort": "OCC_DATE desc"})
    return [_theft(r) for r in d.get("records", [])]


@safe_tool
async def get_bike_thefts_by_year(year: int, limit: int = 20) -> list[dict]:
    """Bike thefts filtered to one year."""
    d = await _get(THEFTS_ID, {
        "filters": '{"OCC_YEAR":"' + str(year) + '"}',
        "limit": limit,
        "sort": "OCC_DATE desc",
    })
    return [_theft(r) for r in d.get("records", [])]


@safe_tool
async def search_bike_thefts(query: str, limit: int = 20) -> list[dict]:
    """Full-text search across bike-theft records (make, colour, location)."""
    d = await _get(THEFTS_ID, {"q": query, "limit": limit})
    return [_theft(r) for r in d.get("records", [])]


# ── Traffic collisions ─────────────────────────────────────────────────

def _collision(r: dict) -> dict:
    return {
        "date": r.get("OCC_DATE"),
        "year": r.get("OCC_YEAR"),
        "hour": r.get("OCC_HOUR"),
        "division": r.get("DIVISION"),
        "neighbourhood": r.get("NEIGHBOURHOOD_158"),
        "fatalities": r.get("FATALITIES"),
        "injury_collisions": r.get("INJURY_COLLISIONS"),
        "property_damage_collisions": r.get("PD_COLLISIONS"),
        "failed_to_remain_collisions": r.get("FTR_COLLISIONS"),
        "automobile": r.get("AUTOMOBILE"),
        "motorcycle": r.get("MOTORCYCLE"),
        "bicycle": r.get("BICYCLE"),
        "pedestrian": r.get("PEDESTRIAN"),
        "lat": r.get("LAT_WGS84"),
        "lon": r.get("LONG_WGS84"),
    }


@safe_tool
async def get_recent_collisions(limit: int = 20) -> list[dict]:
    """Most recent Toronto traffic collision counts."""
    d = await _get(COLLISIONS_ID, {"limit": limit, "sort": "OCC_DATE desc"})
    return [_collision(r) for r in d.get("records", [])]


@safe_tool
async def get_fatal_collisions(limit: int = 20) -> list[dict]:
    """Recent collisions with at least one fatality."""
    d = await _get(COLLISIONS_ID, {
        "filters": '{"FATALITIES":"1"}',
        "limit": limit,
        "sort": "OCC_DATE desc",
    })
    return [_collision(r) for r in d.get("records", [])]


@safe_tool
async def get_collisions_by_neighbourhood(neighbourhood: str, limit: int = 20) -> list[dict]:
    """Collisions in one Toronto neighbourhood.

    neighbourhood: verbatim NEIGHBOURHOOD_158 name (e.g. 'Trinity-Bellwoods',
    'Yorkdale-Glen Park').
    """
    d = await _get(COLLISIONS_ID, {
        "filters": '{"NEIGHBOURHOOD_158":"' + neighbourhood.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "OCC_DATE desc",
    })
    return [_collision(r) for r in d.get("records", [])]


# ── Beach water quality ────────────────────────────────────────────────

def _beach(r: dict) -> dict:
    return {
        "beach_id": r.get("beachId"),
        "beach_name": r.get("beachName"),
        "site_name": r.get("siteName"),
        "sampled": r.get("collectionDate"),
        "e_coli_cfu_per_100ml": r.get("eColi"),
        "comments": r.get("comments"),
    }


@safe_tool
async def get_recent_beach_samples(limit: int = 20) -> list[dict]:
    """Most recent Toronto beach water quality (E. coli) samples."""
    d = await _get(BEACH_ID, {"limit": limit, "sort": "collectionDate desc"})
    return [_beach(r) for r in d.get("records", [])]


@safe_tool
async def get_beach_samples_by_name(beach_name: str, limit: int = 20) -> list[dict]:
    """Samples for one specific beach (exact match).

    beach_name: e.g. 'Sunnyside Beach', 'Cherry Beach'.
    """
    d = await _get(BEACH_ID, {
        "filters": '{"beachName":"' + beach_name.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "collectionDate desc",
    })
    return [_beach(r) for r in d.get("records", [])]


@safe_tool
async def get_safety_stats() -> dict:
    """Row counts across the three datastores."""
    t = await _get(THEFTS_ID, {"limit": 0})
    c = await _get(COLLISIONS_ID, {"limit": 0})
    b = await _get(BEACH_ID, {"limit": 0})
    return {
        "portal": "https://open.toronto.ca",
        "bike_thefts": t.get("total"),
        "traffic_collisions": c.get("total"),
        "beach_water_samples": b.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
