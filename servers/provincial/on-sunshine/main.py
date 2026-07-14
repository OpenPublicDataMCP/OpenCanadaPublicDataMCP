"""Ontario Sunshine List MCP server (Public Sector Salary Disclosure).

Wraps the data.ontario.ca datastore holding Ontario's Public Sector
Salary Disclosure ("Sunshine List") — every Ontario public-sector
employee earning ≥$100k in a given year, published under the Public
Sector Salary Disclosure Act. Search across employer, sector, name,
year. Latest year on datastore: 2020 (205,855 records).
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://data.ontario.ca/api/3/action/datastore_search"
# One datastore per year; expose a map to keep tools simple.
YEAR_RESOURCES = {
    "2020": "23172a73-7b85-49bd-9064-d600d2b21d37",
    "2019": "42130f2c-ed1e-4e19-96c1-c4048e4e86c9",
    "2018": "761dd087-27b2-4953-bfba-2fe4dff99c2c",
    "2017": "b1076b41-7c66-473b-80a1-5e88d93002c6",
    "2016": "5d60e933-99eb-48f1-b62f-dd57ada57621",
    "2015": "5ae5fd45-b482-4f65-be9f-f5f0e113db26",
    "2014": "4cad572d-14c0-4273-91c2-3dcea0eb89c8",
    "2013": "8d0d04a1-6c38-4105-bd59-9f9ac8a5be35",
    "2011": "dc378388-29de-46d5-9cfb-fe585da89aa0",
    "2010": "dc1b7dda-cb0d-4a36-b354-2c23288304f3",
    "2009": "66779f34-bf95-427d-a5d8-f9ba1da1908c",
    "2008": "fbe22505-5e37-4b2e-bf20-e7088a64aad9",
    "2007": "c3c00774-f8ce-4afb-b9e0-6122ba602bfa",
    "2006": "6534f03e-efc2-4448-bb3b-63104d61e8e2",
    "2004": "f456d93d-2046-4086-997d-10edd25299aa",
    "2002": "de10a4f8-cd89-4103-a5c0-07f7e30683dd",
    "2001": "a75ee927-f329-45c4-8bab-49260c3760c4",
    "2000": "43779d69-5adc-4e3e-8c04-374ad0e4adbc",
    "1999": "311a1b48-6719-4071-87f7-0d8992908aa1",
    "1997": "544a3f0a-aed3-4dec-ac29-d4acb3be9ccc",
    "1996": "ed43dcd3-6c33-47b6-bc71-e94be3ce6dc0",
}
LATEST_YEAR = "2020"
TIMEOUT = 30.0
UA = {"User-Agent": "on-sunshine-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("on-sunshine")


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


async def _get(year: str, params: dict) -> dict:
    resource_id = YEAR_RESOURCES.get(year)
    if not resource_id:
        return {"error": f"no datastore for year {year}; "
                          f"available: {sorted(YEAR_RESOURCES)}"}
    params = {"resource_id": resource_id, **params}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("result", {})


def _proj(r: dict) -> dict:
    return {
        "sector": r.get("Sector"),
        "first_name": r.get("First name"),
        "last_name": r.get("Last name"),
        "employer": r.get("Employer"),
        "job_title": r.get("Job title"),
        "salary_cad": r.get("Salary"),
        "benefits_cad": r.get("Benefits"),
        "year": r.get("Year"),
    }


@safe_tool
async def search_by_name(last_name: str, year: str = LATEST_YEAR,
                          limit: int = 20) -> list[dict]:
    """Look up salary disclosures by employee last name.

    year: 4-digit year string. Defaults to latest ({latest}).
    """
    d = await _get(year, {"q": last_name, "limit": limit})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def search_by_employer(employer: str, year: str = LATEST_YEAR,
                              limit: int = 20) -> list[dict]:
    """List disclosed employees at one employer for a given year.

    employer: partial employer name (full-text search).
    """
    d = await _get(year, {"q": employer, "limit": limit})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_by_sector(sector: str, year: str = LATEST_YEAR,
                        limit: int = 20) -> list[dict]:
    """Employees in one broad sector (Colleges, Universities, Municipalities,
    Government of Ontario, Crown Agencies, Hospitals & Boards of Public Health,
    Ontario Power Generation, Judiciary, School Boards, Legislative Assembly,
    Hydro One, Independent Electricity System Operator, Seconded Employees).

    sector: sector name (exact match).
    """
    d = await _get(year, {
        "filters": '{"Sector":"' + sector.replace('"', "'") + '"}',
        "limit": limit,
    })
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def list_years() -> list[dict]:
    """List every Sunshine List year available on the Ontario open-data portal."""
    return [{"year": y, "resource_id": rid} for y, rid in sorted(YEAR_RESOURCES.items(), reverse=True)]


@safe_tool
async def get_sunshine_stats(year: str = LATEST_YEAR) -> dict:
    """Row count for a given year."""
    d = await _get(year, {"limit": 0})
    if isinstance(d, dict) and "error" in d:
        return d
    return {
        "portal": "https://data.ontario.ca",
        "year": year,
        "total_records": d.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
