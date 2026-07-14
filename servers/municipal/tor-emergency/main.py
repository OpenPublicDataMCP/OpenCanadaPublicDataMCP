"""Toronto crime + fire MCP server.

Wraps three CKAN datastores at Toronto Open Data:
  - Neighbourhood Crime Rates  — 158 neighbourhoods × 8 categories × yr
  - Hate Crimes                — 2k+ reported hate-motivated events
  - Fire Services Emergency Incidents (2023+) — 361k dispatch records

Toronto Police Service + Toronto Fire Services publish these datasets.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search"
CRIME_RATES_ID = "d4160604-9f3e-4589-8821-9fd70fa350b3"
HATE_CRIMES_ID = "b8066585-a284-4661-8b62-d01955a1f6cd"
FIRE_INCIDENTS_ID = "3f499c4a-258d-434b-9ec6-ebd5f980c1d0"
TIMEOUT = 30.0
UA = {"User-Agent": "tor-emergency-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("tor-emergency")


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


# ── Crime rates (neighbourhood × category × year) ─────────────────────

@safe_tool
async def get_crime_rates_by_neighbourhood(neighbourhood: str, limit: int = 3) -> list[dict]:
    """Neighbourhood-level crime rates (counts + rates) across 8 categories
    (assault, break & enter, homicide, robbery, shootings, auto theft,
    bike theft, theft over $5k) by year.

    neighbourhood: partial neighbourhood name match (AREA_NAME).
    """
    d = await _get(CRIME_RATES_ID, {"q": neighbourhood, "limit": limit})
    return d.get("records", [])


@safe_tool
async def list_neighbourhoods(limit: int = 200) -> list[dict]:
    """List every Toronto neighbourhood tracked in the crime-rates dataset."""
    d = await _get(CRIME_RATES_ID, {"limit": limit,
                                     "fields": "AREA_NAME,HOOD_ID"})
    return d.get("records", [])


# ── Hate crimes ────────────────────────────────────────────────────────

def _hate(r: dict) -> dict:
    biases = []
    for k in ("AGE_BIAS", "RACE_BIAS", "ETHNICITY_BIAS", "LANGUAGE_BIAS",
              "RELIGION_BIAS", "SEXUAL_ORIENTATION_BIAS", "GENDER_BIAS",
              "MENTAL_OR_PHYSICAL_DISABILITY"):
        v = r.get(k)
        if v and v != "None":
            biases.append(f"{k.replace('_BIAS','').replace('_',' ').title()}: {v}")
    return {
        "id": r.get("EVENT_UNIQUE_ID"),
        "occurred_year": r.get("OCCURRENCE_YEAR"),
        "occurred_date": r.get("OCCURRENCE_DATE"),
        "reported_date": r.get("REPORTED_DATE"),
        "division": r.get("DIVISION"),
        "location_type": r.get("LOCATION_TYPE"),
        "biases": biases,
        "primary_offence": r.get("PRIMARY_OFFENCE"),
    }


@safe_tool
async def get_recent_hate_crimes(limit: int = 20) -> list[dict]:
    """Most recent Toronto hate-crime reports."""
    d = await _get(HATE_CRIMES_ID, {"limit": limit, "sort": "REPORTED_DATE desc"})
    return [_hate(r) for r in d.get("records", [])]


@safe_tool
async def get_hate_crimes_by_year(year: int, limit: int = 20) -> list[dict]:
    """Hate-crime reports filtered to one year."""
    d = await _get(HATE_CRIMES_ID, {
        "filters": '{"OCCURRENCE_YEAR":"' + str(year) + '"}',
        "limit": limit,
        "sort": "OCCURRENCE_DATE desc",
    })
    return [_hate(r) for r in d.get("records", [])]


# ── Fire incidents ─────────────────────────────────────────────────────

def _fire(r: dict) -> dict:
    return {
        "incident_number": r.get("INCIDENT_NUMBER"),
        "initial_call_type": r.get("Initial_CAD_Event_Call_Type"),
        "final_incident_type": r.get("Final_Incident_Type"),
        "alarm_level": r.get("Event_Alarm_Level"),
        "station_area": r.get("Incident_Station_Area"),
        "ward": r.get("Incident_Ward"),
        "intersection": r.get("Intersection"),
        "alarm_time": r.get("TFS_Alarm_Time"),
        "arrival_time": r.get("TFS_Arrival_Time"),
        "cleared_time": r.get("Last_TFS_Unit_Clear_Time"),
        "persons_rescued": r.get("Persons_Rescued"),
    }


@safe_tool
async def get_recent_fire_incidents(limit: int = 20) -> list[dict]:
    """Most recent Toronto Fire Services dispatch incidents (2023+)."""
    d = await _get(FIRE_INCIDENTS_ID, {"limit": limit, "sort": "TFS_Alarm_Time desc"})
    return [_fire(r) for r in d.get("records", [])]


@safe_tool
async def search_fire_incidents(query: str, limit: int = 20) -> list[dict]:
    """Full-text search fire incidents by intersection, incident type, etc."""
    d = await _get(FIRE_INCIDENTS_ID, {"q": query, "limit": limit})
    return [_fire(r) for r in d.get("records", [])]


@safe_tool
async def get_emergency_stats() -> dict:
    """Row counts across the three datastores."""
    cr = await _get(CRIME_RATES_ID, {"limit": 0})
    hc = await _get(HATE_CRIMES_ID, {"limit": 0})
    fi = await _get(FIRE_INCIDENTS_ID, {"limit": 0})
    return {
        "portal": "https://open.toronto.ca",
        "neighbourhoods_tracked": cr.get("total"),
        "hate_crime_records": hc.get("total"),
        "fire_incident_records": fi.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
