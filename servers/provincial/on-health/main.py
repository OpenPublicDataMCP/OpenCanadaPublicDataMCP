"""Ontario public-health MCP server.

Wraps data.ontario.ca datastores covering:
  - COVID-19 hospital + ICU census by Ontario Health region (10.2k rows)
  - Adult + pediatric ICU bed capacity + occupancy (1.6k rows)
  - COVID-19 vaccine data (province-wide + by PHU + by age)
  - Rabies cases annual summary + by municipality
  - COVID-19 fatalities by fatality type
  - COVID-19 testing % positivity by age group

Ontario Public Health Ontario / Ontario Ministry of Health datasets.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://data.ontario.ca/api/3/action/datastore_search"
HOSP_ID = "e760480e-1f95-4634-a923-98161cfb02fa"
ICU_ID = "c7f2590f-362a-498f-a06c-da127ec41a33"
VAX_ID = "8a89caa9-511c-4568-af89-7f2174b4378c"
VAX_PHU_ID = "2a362139-b782-43b1-b3cb-078a2ef19524"
RABIES_ID = "4200f198-e37b-4956-b91d-91f4a8854341"
COVID_DEATHS_ID = "3273c977-416f-407e-86d2-1e45a7261e7b"
COVID_POS_ID = "05214a0d-d8d9-4ea4-8d2a-f6e3833ba471"
TIMEOUT = 30.0
UA = {"User-Agent": "on-health-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("on-health")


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


# ── COVID hospitalisations + ICU ──────────────────────────────────────

@safe_tool
async def get_recent_covid_hospitalizations(limit: int = 10) -> list[dict]:
    """Most recent COVID-19 hospital + ICU census by OH region."""
    d = await _get(HOSP_ID, {"limit": limit, "sort": "date desc"})
    return d.get("records", [])


@safe_tool
async def get_icu_bed_capacity(limit: int = 10) -> list[dict]:
    """Adult + pediatric ICU bed capacity + occupancy (province-wide)."""
    d = await _get(ICU_ID, {"limit": limit, "sort": "date desc"})
    return d.get("records", [])


# ── Vaccines ──────────────────────────────────────────────────────────

@safe_tool
async def get_vaccine_totals(limit: int = 10) -> list[dict]:
    """Province-wide COVID-19 vaccine administration totals over time."""
    d = await _get(VAX_ID, {"limit": limit, "sort": "report_date desc"})
    return d.get("records", [])


@safe_tool
async def get_vaccine_by_phu(phu_name: str | None = None,
                               limit: int = 20) -> list[dict]:
    """COVID-19 vaccine data by Public Health Unit + age.

    phu_name: partial PHU name (case-insensitive).
    """
    params: dict = {"limit": limit, "sort": "Date desc"}
    if phu_name:
        params["q"] = phu_name
    d = await _get(VAX_PHU_ID, params)
    return d.get("records", [])


# ── COVID deaths + positivity ─────────────────────────────────────────

@safe_tool
async def get_covid_deaths_by_type(limit: int = 10) -> list[dict]:
    """COVID-19 deaths broken down by fatality type."""
    d = await _get(COVID_DEATHS_ID, {"limit": limit})
    return d.get("records", [])


@safe_tool
async def get_covid_positivity_by_age(limit: int = 20) -> list[dict]:
    """Ontario COVID-19 testing % positive rate by age group."""
    d = await _get(COVID_POS_ID, {"limit": limit})
    return d.get("records", [])


# ── Rabies (non-COVID) ────────────────────────────────────────────────

@safe_tool
async def get_rabies_cases(limit: int = 20) -> list[dict]:
    """Annual rabies cases in Ontario summary."""
    d = await _get(RABIES_ID, {"limit": limit})
    return d.get("records", [])


@safe_tool
async def get_on_health_stats() -> dict:
    """Row counts across all datastores."""
    h = await _get(HOSP_ID, {"limit": 0})
    i = await _get(ICU_ID, {"limit": 0})
    v = await _get(VAX_ID, {"limit": 0})
    r = await _get(RABIES_ID, {"limit": 0})
    return {
        "portal": "https://data.ontario.ca",
        "hospital_icu_rows": h.get("total"),
        "icu_capacity_rows": i.get("total"),
        "vaccine_rows": v.get("total"),
        "rabies_rows": r.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
