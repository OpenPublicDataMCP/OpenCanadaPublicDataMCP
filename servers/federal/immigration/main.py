"""Canadian immigration statistics MCP server (IRCC via Open Gov CKAN).

Wraps IRCC's asylum-claims dataset. Country-wide + provincial breakdown
of asylum claimants by province of claim, age, and claim year.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/en/api/action/datastore_search"
ASYLUM_ID = "bdac348b-7ea8-46a6-9cd8-47a449200728"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-immigration-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-immigration")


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


def _asylum(r: dict) -> dict:
    return {
        "year": r.get("EN_YEAR"),
        "quarter": r.get("EN_QUARTER"),
        "month": r.get("EN_MONTH"),
        "province_or_territory": r.get("EN_PROVINCE_TERRITORY"),
        "age": r.get("EN_AGE"),
        "count": r.get("TOTAL"),
    }


@safe_tool
async def get_asylum_claims_by_province(province: str, limit: int = 30) -> list[dict]:
    """Asylum claims filtered to a province/territory.

    province: exact match on EN_PROVINCE_TERRITORY (e.g. 'Ontario', 'Quebec',
    'British Columbia', 'Nova Scotia', 'Total for Canada' for national totals).
    """
    d = await _get(ASYLUM_ID, {
        "filters": '{"EN_PROVINCE_TERRITORY":"' + province.replace('"', "'") + '"}',
        "limit": limit,
    })
    return [_asylum(r) for r in d.get("records", [])]


@safe_tool
async def get_asylum_claims_by_year(year: int, limit: int = 30) -> list[dict]:
    """Asylum claims filtered to a claim year."""
    d = await _get(ASYLUM_ID, {
        "filters": '{"EN_YEAR":"' + str(year) + '"}',
        "limit": limit,
    })
    return [_asylum(r) for r in d.get("records", [])]


@safe_tool
async def get_recent_asylum_claims(limit: int = 20) -> list[dict]:
    """Most recent asylum-claim records."""
    d = await _get(ASYLUM_ID, {"limit": limit, "sort": "EN_YEAR desc"})
    return [_asylum(r) for r in d.get("records", [])]


@safe_tool
async def get_immigration_stats() -> dict:
    """Overview counts."""
    d = await _get(ASYLUM_ID, {"limit": 0})
    return {
        "portal": "https://open.canada.ca/data/",
        "asylum_records": d.get("total"),
        "resource_id": ASYLUM_ID,
        "note": "Asylum claimants by Province/Territory of Claim, Age and Claim Year (IRCC monthly)",
    }


if __name__ == "__main__":
    mcp.run()
