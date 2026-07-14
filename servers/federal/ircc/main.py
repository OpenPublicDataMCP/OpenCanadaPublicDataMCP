"""IRCC (Immigration, Refugees and Citizenship Canada) processing times MCP.

Wraps the official IRCC processing-times JSON feeds published at
canada.ca/content/dam/ircc/documents/json/. No auth.

Covers permanent + temporary residence lines: visitors, super visas,
students, workers, family sponsorships, refugees, citizenship, etc.
"""

from __future__ import annotations

import functools
import time

import httpx
from mcp.server.fastmcp import FastMCP

TIMES_URL = "https://www.canada.ca/content/dam/ircc/documents/json/data-ptime-en.json"
COUNTRIES_URL = "https://www.canada.ca/content/dam/ircc/documents/json/data-country-name-en.json"
TIMEOUT = 20.0
UA = {"User-Agent": "ircc-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("ircc-processing-times")

_CACHE: dict = {}
_CACHE_TTL = 3600  # 1 hour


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
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(url)
        r.raise_for_status()
    d = r.json()
    _CACHE[key] = {"data": d, "at": now}
    return d


# ── Tools ────────────────────────────────────────────────────────────────

@safe_tool
async def list_application_types() -> list[str]:
    """List the IRCC application categories in the processing-times feed."""
    d = await _fetch("times", TIMES_URL)
    if isinstance(d, dict) and "error" in d:
        return [d]
    return list(d.keys())


@safe_tool
async def get_processing_times(application_type: str) -> dict:
    """Processing times for one application category.

    application_type: use list_application_types() to see valid values.
    Common ones: 'visitor-outside-canada', 'supervisa', 'study', 'work',
    'child_dependent', 'child_adopted', 'refugees_gov', 'refugees_private',
    'citizenship_grant', 'spousal_outside', 'passport'.
    """
    d = await _fetch("times", TIMES_URL)
    if isinstance(d, dict) and "error" in d:
        return d
    if application_type not in d:
        return {"error": f"unknown application type '{application_type}'; "
                          f"see list_application_types()"}
    return {"application_type": application_type, "data": d[application_type]}


@safe_tool
async def get_processing_time_by_country(application_type: str, country: str) -> dict:
    """Processing time for an application type filtered to one applicant country.

    country: the applicant's country of residence/citizenship name in English
    (e.g. 'India', 'Philippines', 'Nigeria'). Use list_countries() to see values.
    """
    d = await _fetch("times", TIMES_URL)
    if isinstance(d, dict) and "error" in d:
        return d
    section = d.get(application_type)
    if section is None:
        return {"error": f"unknown application type '{application_type}'"}
    country_lc = country.strip().lower()
    if isinstance(section, dict):
        for k, v in section.items():
            if k.strip().lower() == country_lc:
                return {"application_type": application_type, "country": k, "time": v}
    if isinstance(section, list):
        for entry in section:
            if isinstance(entry, dict):
                for k in ("country", "country_name", "name"):
                    if (entry.get(k) or "").strip().lower() == country_lc:
                        return {"application_type": application_type,
                                "country": entry.get(k), "time": entry}
    return {"error": f"no processing time for {application_type}/{country}"}


@safe_tool
async def list_countries() -> list[str]:
    """List countries recognised in the IRCC processing-times country-name feed."""
    d = await _fetch("countries", COUNTRIES_URL)
    if isinstance(d, dict) and "error" in d:
        return [d]
    names = d.get("country-name") or d.get("countries") or []
    if isinstance(names, dict):
        return list(names.values())
    if isinstance(names, list):
        return [c if isinstance(c, str) else (c.get("name") or str(c)) for c in names]
    return []


if __name__ == "__main__":
    mcp.run()
