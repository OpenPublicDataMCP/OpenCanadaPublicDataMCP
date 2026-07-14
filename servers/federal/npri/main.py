"""NPRI (National Pollutant Release Inventory) MCP server.

Wraps ECCC's ArcGIS REST endpoint for NPRI facility locations:
maps-cartes.ec.gc.ca/arcgis/rest/services/STB_DGST/NPRI/MapServer/0.

Every Canadian industrial facility required to report to the NPRI —
7,700+ points nationally. Query by province, city, NAICS sector,
census metro area, ecozone, or free-text company name.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://maps-cartes.ec.gc.ca/arcgis/rest/services/STB_DGST/NPRI/MapServer/0/query"
TIMEOUT = 30.0
UA = {"User-Agent": "npri-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("npri-canada")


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


async def _query(where: str, limit: int = 30) -> list[dict]:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params={
            "where": where,
            "outFields": "*",
            "returnGeometry": "false",
            "resultRecordCount": limit,
            "f": "json",
        })
        r.raise_for_status()
    return r.json().get("features", [])


def _facility(f: dict) -> dict:
    a = f.get("attributes") or {}
    return {
        "npri_id": a.get("NpriID"),
        "report_year": a.get("ReportYear"),
        "company": a.get("CompanyName"),
        "facility": a.get("FacilityName"),
        "address": a.get("Address1"),
        "city": a.get("City"),
        "province": a.get("ProvinceCode"),
        "postal": a.get("PostalZip"),
        "naics_code": a.get("NAICS__Code_SCIAN"),
        "sector": a.get("SectorDescriptionEn"),
        "census_division": a.get("CensusDivisionEn"),
        "census_subdivision": a.get("CensusSubdivisionEn"),
        "cma": a.get("CensusMetropolitanAreaEn"),
        "economic_region": a.get("EconomicRegionEn"),
        "ecozone": a.get("EcozoneEnglish"),
        "latitude": a.get("Latitude"),
        "longitude": a.get("Longitude"),
    }


@safe_tool
async def get_facilities_by_province(province_code: str, limit: int = 30) -> list[dict]:
    """NPRI reporting facilities in one province/territory.

    province_code: 2-letter code (AB, BC, SK, MB, ON, QC, NB, NS, PE, NL, YT, NT, NU).
    """
    pc = province_code.strip().upper()[:2]
    fs = await _query(f"ProvinceCode = '{pc}'", limit)
    return [_facility(f) for f in fs]


@safe_tool
async def search_facilities_by_company(query: str, limit: int = 20) -> list[dict]:
    """Search NPRI facilities by company or facility name substring."""
    q = query.replace("'", "''").upper()
    fs = await _query(f"UPPER(CompanyName) LIKE '%{q}%' OR UPPER(FacilityName) LIKE '%{q}%'", limit)
    return [_facility(f) for f in fs]


@safe_tool
async def get_facilities_by_sector(sector_query: str, limit: int = 30) -> list[dict]:
    """NPRI facilities by NAICS sector description substring.

    sector_query: e.g. 'Oil and Gas', 'Cement', 'Steel', 'Mining'.
    """
    q = sector_query.replace("'", "''").upper()
    fs = await _query(f"UPPER(SectorDescriptionEn) LIKE '%{q}%'", limit)
    return [_facility(f) for f in fs]


@safe_tool
async def get_facilities_by_city(city: str, limit: int = 30) -> list[dict]:
    """NPRI facilities in one city (exact match on City column)."""
    q = city.replace("'", "''")
    fs = await _query(f"City = '{q}'", limit)
    return [_facility(f) for f in fs]


@safe_tool
async def count_facilities(where: str = "1=1") -> dict:
    """Count facilities matching a SQL-like WHERE clause without downloading.

    Example: ProvinceCode = 'AB' AND UPPER(SectorDescriptionEn) LIKE '%OIL%'
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params={
            "where": where, "returnCountOnly": "true", "f": "json",
        })
        r.raise_for_status()
    return {"where": where, "count": r.json().get("count")}


@safe_tool
async def get_npri_stats() -> dict:
    """Overview counts."""
    r = await count_facilities("1=1")
    return {"portal": "https://open.canada.ca/data/en/dataset/06022cc0-a31e-4b4c-850d-d4dccda5f3ac",
            "total_facilities": r.get("count"),
            "arcgis": BASE}


if __name__ == "__main__":
    mcp.run()
