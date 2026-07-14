"""Federal grants + contributions MCP server (Open Government Portal).

Wraps the Proactive Disclosure - Grants and Contributions dataset via
CKAN's datastore_search API. ~1.3 million records: recipient, program,
value, dates, federal riding, department, purpose. Updated quarterly.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/en/api/action/datastore_search"
RESOURCE_ID = "1d15a62f-5656-49ad-8c88-f40ce689d831"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-grants-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-grants")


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
        "reference": r.get("ref_number"),
        "recipient": r.get("recipient_legal_name"),
        "recipient_operating_name": r.get("recipient_operating_name"),
        "recipient_type": r.get("recipient_type"),
        "recipient_city": r.get("recipient_city"),
        "recipient_province": r.get("recipient_province"),
        "recipient_country": r.get("recipient_country"),
        "federal_riding": r.get("federal_riding_name_en"),
        "department": r.get("owner_org_title"),
        "program_name": r.get("prog_name_en"),
        "agreement_title": r.get("agreement_title_en"),
        "agreement_type": r.get("agreement_type"),
        "agreement_value_cad": r.get("agreement_value"),
        "agreement_start": r.get("agreement_start_date"),
        "agreement_end": r.get("agreement_end_date"),
        "description": (r.get("description_en") or "")[:400],
    }


@safe_tool
async def get_recent_grants(limit: int = 20) -> list[dict]:
    """Most recently reported federal grants + contributions.

    Sorted by agreement_start_date desc.
    """
    d = await _get({"limit": limit, "sort": "agreement_start_date desc"})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_grants_by_recipient(recipient_name: str, limit: int = 20) -> list[dict]:
    """Grants / contributions issued to one recipient (exact legal name).

    recipient_name: exact recipient_legal_name. Case-sensitive.
    """
    d = await _get({
        "filters": '{"recipient_legal_name":"' + recipient_name.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "agreement_start_date desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_grants_by_department(department_title: str, limit: int = 20) -> list[dict]:
    """Grants + contributions by owning department.

    department_title: e.g. 'Innovation, Science and Economic Development Canada'.
    """
    d = await _get({
        "filters": '{"owner_org_title":"' + department_title.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "agreement_start_date desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_grants_by_riding(riding_name: str, limit: int = 20) -> list[dict]:
    """Grants + contributions delivered in one federal electoral district.

    riding_name: exact federal_riding_name_en (e.g. 'Toronto Centre',
    'Skeena--Bulkley Valley').
    """
    d = await _get({
        "filters": '{"federal_riding_name_en":"' + riding_name.replace('"', "'") + '"}',
        "limit": limit,
        "sort": "agreement_start_date desc",
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_largest_grants(limit: int = 10) -> list[dict]:
    """Largest federal grants + contributions by value across the catalogue.

    Note: CKAN sorts agreement_value lexicographically (it's a text field).
    Results are the top slice by text-sort — for a true numeric top you'd
    need to fetch a wider batch and sort client-side.
    """
    d = await _get({"limit": limit, "sort": "agreement_value desc"})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_grants_stats() -> dict:
    """Overview counts."""
    d = await _get({"limit": 0})
    return {"portal": "https://open.canada.ca/data/",
            "total_grants_contributions": d.get("total"),
            "resource_id": RESOURCE_ID}


if __name__ == "__main__":
    mcp.run()
