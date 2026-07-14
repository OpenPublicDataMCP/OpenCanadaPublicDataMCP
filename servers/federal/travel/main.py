"""Federal senior-officer travel + hospitality expenses MCP server.

Wraps two Open Government CKAN datastores:
  - Travel Expenses     (~150k records) — per-trip disclosures for senior
    officials + ministers + parliamentary secretaries
  - Hospitality Expenses (~110k records) — event-based hospitality spending

Each record: name, purpose, destinations, itemised costs (airfare, lodging,
meals, other), total, department.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/en/api/action/datastore_search"
TRAVEL_ID = "8282db2a-878f-475c-af10-ad56aa8fa72c"
HOSPITALITY_ID = "7b301f1a-2a7a-48bd-9ea9-e0ac4a5313ed"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-travel-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-travel-hospitality")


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


def _travel(r: dict) -> dict:
    return {
        "ref": r.get("ref_number"),
        "official": r.get("name"),
        "title": r.get("title_en"),
        "purpose": r.get("purpose_en"),
        "destination": r.get("destination_en"),
        "start_date": r.get("start_date"),
        "end_date": r.get("end_date"),
        "airfare_cad": r.get("airfare"),
        "other_transport_cad": r.get("other_transport"),
        "lodging_cad": r.get("lodging"),
        "meals_cad": r.get("meals"),
        "other_expenses_cad": r.get("other_expenses"),
        "total_cad": r.get("total"),
        "department": r.get("owner_org_title"),
    }


def _hospitality(r: dict) -> dict:
    return {
        "ref": r.get("ref_number"),
        "official": r.get("name"),
        "title": r.get("title_en"),
        "description": r.get("description_en"),
        "location": r.get("location_en"),
        "vendor": r.get("vendor_en"),
        "start_date": r.get("start_date"),
        "end_date": r.get("end_date"),
        "employee_attendees": r.get("employee_attendees"),
        "guest_attendees": r.get("guest_attendees"),
        "total_cad": r.get("total"),
        "department": r.get("owner_org_title"),
    }


# ── Travel ─────────────────────────────────────────────────────────────

@safe_tool
async def get_recent_travel(limit: int = 20) -> list[dict]:
    """Most recent federal senior-official travel expense records."""
    d = await _get(TRAVEL_ID, {"limit": limit, "sort": "start_date desc"})
    return [_travel(r) for r in d.get("records", [])]


@safe_tool
async def get_travel_by_official(name: str, limit: int = 20) -> list[dict]:
    """Travel records for one senior official (exact name match).

    name: verbatim official name as it appears in disclosures.
    """
    d = await _get(TRAVEL_ID, {
        "filters": '{"name":"' + name.replace('"', "'") + '"}',
        "limit": limit, "sort": "start_date desc",
    })
    return [_travel(r) for r in d.get("records", [])]


@safe_tool
async def get_travel_by_department(department_title: str, limit: int = 20) -> list[dict]:
    """Travel records by owning department."""
    d = await _get(TRAVEL_ID, {
        "filters": '{"owner_org_title":"' + department_title.replace('"', "'") + '"}',
        "limit": limit, "sort": "start_date desc",
    })
    return [_travel(r) for r in d.get("records", [])]


# ── Hospitality ────────────────────────────────────────────────────────

@safe_tool
async def get_recent_hospitality(limit: int = 20) -> list[dict]:
    """Most recent federal hospitality expense records."""
    d = await _get(HOSPITALITY_ID, {"limit": limit, "sort": "start_date desc"})
    return [_hospitality(r) for r in d.get("records", [])]


@safe_tool
async def get_hospitality_by_department(department_title: str, limit: int = 20) -> list[dict]:
    """Hospitality records by owning department."""
    d = await _get(HOSPITALITY_ID, {
        "filters": '{"owner_org_title":"' + department_title.replace('"', "'") + '"}',
        "limit": limit, "sort": "start_date desc",
    })
    return [_hospitality(r) for r in d.get("records", [])]


@safe_tool
async def get_travel_stats() -> dict:
    """Overview counts across both datasets."""
    tv = await _get(TRAVEL_ID, {"limit": 0})
    hs = await _get(HOSPITALITY_ID, {"limit": 0})
    return {
        "portal": "https://open.canada.ca/data/",
        "travel_records": tv.get("total"),
        "hospitality_records": hs.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
