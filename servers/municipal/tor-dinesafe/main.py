"""Toronto DineSafe MCP server.

Wraps the DineSafe datastore at ckan0.cf.opendata.inter.prod-toronto.ca
— every restaurant/food-service inspection in the City of Toronto by
Toronto Public Health. ~105k historical records with per-inspection
outcome (Pass / Conditional Pass / Closed), infraction description,
severity, and fine amount if any.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search"
RESOURCE_ID = "ad342031-a0eb-4f5e-a2c6-61a499047993"
TIMEOUT = 30.0
UA = {"User-Agent": "tor-dinesafe-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("tor-dinesafe")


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


async def _get(params: dict) -> dict:
    params = {"resource_id": RESOURCE_ID, **params}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("result", {})


def _proj(r: dict) -> dict:
    return {
        "establishment": r.get("estName"),
        "address": r.get("address"),
        "inspection_date": r.get("inspectionDate"),
        "inspection_status": r.get("inspectionStatus"),
        "observation": r.get("observation"),
        "infraction_type": r.get("typeDesc"),
        "deficiency": r.get("deficiencyDesc"),
        "severity": r.get("severity"),
        "outcome_desc": r.get("OutcomeDesc"),
        "amount_fined_cad": r.get("amountFined"),
        "latitude": r.get("latitude"),
        "longitude": r.get("longitude"),
    }


@safe_tool
async def search_establishments(name: str, limit: int = 20) -> list[dict]:
    """Search DineSafe inspection records by establishment name (full-text).

    name: partial restaurant/cafe/food-service name.
    """
    d = await _get({"q": name, "limit": limit})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_recent_inspections(limit: int = 20) -> list[dict]:
    """Most recent DineSafe inspection records (sorted by date desc)."""
    d = await _get({"limit": limit, "sort": "inspectionDate desc"})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_inspections_with_critical_violations(limit: int = 20) -> list[dict]:
    """Recent inspections with critical severity violations.

    Filters severity to 'C - Crucial' — the highest severity level in DineSafe.
    """
    d = await _get({
        "filters": '{"severity":"C - Crucial"}',
        "limit": limit,
        "sort": "inspectionDate desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_inspections_by_status(status: str = "Closed", limit: int = 20) -> list[dict]:
    """Recent inspections filtered by outcome status.

    status: 'Pass' | 'Conditional Pass' | 'Closed'. Default 'Closed'.
    """
    d = await _get({
        "filters": '{"inspectionStatus":"' + status + '"}',
        "limit": limit,
        "sort": "inspectionDate desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_dinesafe_stats() -> dict:
    """Portal counts + tips."""
    d = await _get({"limit": 0})
    return {"portal": "https://open.toronto.ca/dataset/dinesafe/",
            "total_records": d.get("total"),
            "resource_id": RESOURCE_ID}


if __name__ == "__main__":
    mcp.run()
