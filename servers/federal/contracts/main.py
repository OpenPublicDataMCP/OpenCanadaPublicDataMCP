"""Federal contract history MCP server (Open Government Portal datastore).

Wraps the Proactive Publication Contracts Over $10K dataset via CKAN's
datastore_search API. ~1.29 million contract records: vendor, value,
department, dates, commodity, procurement method, indigenous business
status, and more. Updated quarterly.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/en/api/action/datastore_search"
RESOURCE_ID = "fac950c0-00d5-4ec1-a4d3-9cbebf98a305"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-contracts-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-contracts")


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
        "reference": r.get("reference_number"),
        "vendor": r.get("vendor_name"),
        "vendor_country": r.get("country_of_vendor"),
        "department": r.get("owner_org_title"),
        "contract_date": r.get("contract_date"),
        "contract_value_cad": r.get("contract_value"),
        "original_value_cad": r.get("original_value"),
        "amendment_value_cad": r.get("amendment_value"),
        "description_en": r.get("description_en"),
        "commodity_type": r.get("commodity_type"),
        "solicitation_procedure": r.get("solicitation_procedure"),
        "indigenous_business": r.get("indigenous_business"),
        "delivery_date": r.get("delivery_date"),
    }


@safe_tool
async def get_recent_contracts(limit: int = 20) -> list[dict]:
    """Most recently reported federal contracts (sorted by contract_date desc)."""
    d = await _get({"limit": limit, "sort": "contract_date desc"})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_contracts_by_vendor(vendor_name: str, limit: int = 20) -> list[dict]:
    """Contracts issued to one vendor (exact match on vendor_name).

    vendor_name: verbatim vendor name (case-sensitive). Try search_contracts
    first if you don't know the exact form.
    """
    d = await _get({
        "filters": '{"vendor_name":"' + vendor_name.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "contract_date desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_contracts_by_department(department_title: str, limit: int = 20) -> list[dict]:
    """Contracts by owning department.

    department_title: e.g. 'Department of National Defence',
    'Public Services and Procurement Canada'.
    """
    d = await _get({
        "filters": '{"owner_org_title":"' + department_title.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "contract_date desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_largest_contracts(limit: int = 10) -> list[dict]:
    """Largest federal contracts by value across the catalogue."""
    d = await _get({"limit": limit, "sort": "contract_value desc"})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_contract_stats() -> dict:
    """Overview counts."""
    d = await _get({"limit": 0})
    return {"portal": "https://open.canada.ca/data/",
            "total_contracts": d.get("total"), "resource_id": RESOURCE_ID}


if __name__ == "__main__":
    mcp.run()
