"""Public Health Agency of Canada (PHAC) MCP server.

Wraps health-infobase.canada.ca time-series feeds — no auth.
Covers COVID-19 (weekly, by province, deaths + cases + vaccination),
mpox, and sexually transmitted infections (STI) surveillance.
"""

from __future__ import annotations

import functools
import time

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://health-infobase.canada.ca/src/data"
TIMEOUT = 30.0
UA = {"User-Agent": "phac-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("phac")

_CACHE: dict = {}
_CACHE_TTL = 900  # 15 min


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


async def _fetch(key: str, url: str):
    now = time.time()
    if key in _CACHE and now - _CACHE[key]["at"] < _CACHE_TTL:
        return _CACHE[key]["data"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url)
        r.raise_for_status()
    d = r.json()
    _CACHE[key] = {"data": d, "at": now}
    return d


# ── COVID-19 ─────────────────────────────────────────────────────────────

@safe_tool
async def get_covid_by_province(province_name: str, limit: int = 10) -> list[dict]:
    """Weekly COVID-19 case + death reports for a province.

    province_name: 'British Columbia', 'Ontario', 'Quebec', 'Alberta', etc.
    Returns most recent `limit` reporting weeks.
    """
    d = await _fetch("covid19", f"{BASE}/covidLive/covid19.json")
    if isinstance(d, dict) and "error" in d:
        return [d]
    match = [row for row in d if row.get("prname", "").lower() == province_name.lower()]
    match.sort(key=lambda r: r.get("date", ""), reverse=True)
    return [{
        "date": row.get("date"),
        "reporting_week": row.get("reporting_week"),
        "reporting_year": row.get("reporting_year"),
        "total_cases": row.get("totalcases"),
        "cases_last7": row.get("numtotal_last7"),
        "avg_daily_cases_last7": row.get("avgcases_last7"),
        "total_deaths": row.get("numdeaths"),
        "deaths_last7": row.get("numdeaths_last7"),
    } for row in match[:limit]]


@safe_tool
async def get_covid_latest_snapshot() -> list[dict]:
    """Latest weekly COVID-19 snapshot for every province + Canada."""
    d = await _fetch("covid19", f"{BASE}/covidLive/covid19.json")
    if isinstance(d, dict) and "error" in d:
        return [d]
    by_prov: dict[str, dict] = {}
    for row in d:
        p = row.get("prname")
        if not p:
            continue
        if p not in by_prov or (row.get("date") or "") > (by_prov[p].get("date") or ""):
            by_prov[p] = row
    out = [{
        "province": r.get("prname"),
        "date": r.get("date"),
        "total_cases": r.get("totalcases"),
        "total_deaths": r.get("numdeaths"),
        "cases_last7": r.get("numtotal_last7"),
        "deaths_last7": r.get("numdeaths_last7"),
    } for r in by_prov.values()]
    def _int(v):
        try: return int(v)
        except (TypeError, ValueError): return 0
    return sorted(out, key=lambda x: -_int(x.get("total_cases")))


@safe_tool
async def get_covid_vaccination() -> list[dict]:
    """Latest COVID-19 vaccination administration by province."""
    d = await _fetch("vax", f"{BASE}/covidLive/vaccination-administration.json")
    if isinstance(d, dict) and "error" in d:
        return [d]
    latest_by_prov: dict[str, dict] = {}
    for row in d:
        p = row.get("prename") or row.get("prename_short") or row.get("pruid")
        if not p:
            continue
        as_of = row.get("as_of_date") or row.get("date") or ""
        if p not in latest_by_prov or as_of > (latest_by_prov[p].get("as_of_date", "")):
            latest_by_prov[p] = row
    return [{
        "province": r.get("prename") or r.get("prename_short"),
        "as_of_date": r.get("as_of_date") or r.get("date"),
        "doses_administered": r.get("numtotal_all_administered")
                              or r.get("numtotal_atleast1dose"),
        "at_least_one_dose": r.get("numtotal_atleast1dose"),
        "fully_vaccinated": r.get("numtotal_fully"),
        "additional_dose": r.get("numtotal_additional"),
    } for r in latest_by_prov.values()]


# ── mpox ─────────────────────────────────────────────────────────────────

@safe_tool
async def get_mpox_cases() -> list[dict]:
    """Latest mpox (formerly monkeypox) case counts by province."""
    d = await _fetch("mpox", f"{BASE}/mpox/mpox.json")
    if isinstance(d, dict) and "error" in d:
        return [d]
    latest: dict[str, dict] = {}
    for row in d:
        p = row.get("prename") or row.get("province") or row.get("prname")
        if not p:
            continue
        dt = row.get("date") or row.get("as_of_date") or ""
        if p not in latest or dt > latest[p].get("date", ""):
            latest[p] = row
    return [{
        "province": v.get("prename") or v.get("province") or v.get("prname"),
        "date": v.get("date") or v.get("as_of_date"),
        "cases": v.get("cases") or v.get("count") or v.get("total_cases"),
    } for v in latest.values() if any(
        v.get(k) for k in ("cases", "count", "total_cases"))]


# ── STI surveillance ─────────────────────────────────────────────────────

@safe_tool
async def get_sti_surveillance() -> list[dict]:
    """National-level annual STI surveillance (chlamydia, gonorrhea, syphilis)."""
    d = await _fetch("sti_canada", f"{BASE}/std/canada.json")
    if isinstance(d, dict) and "error" in d:
        return [d]
    if not isinstance(d, list):
        return [{"error": "unexpected payload shape"}]
    return d[:200]


if __name__ == "__main__":
    mcp.run()
