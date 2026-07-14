"""Toronto short-term rental registrations MCP server.

Wraps the Short Term Rentals Registration datastore at Toronto CKAN.
~8,800 currently registered STR properties (Airbnb/VRBO/etc) required
to hold a City of Toronto registration to operate legally.

Search by address / ward / postal / property type.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/datastore_search"
RESOURCE_ID = "f4659cc1-8985-4e4a-a702-ae24352271e0"
TIMEOUT = 30.0
UA = {"User-Agent": "tor-str-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("tor-str")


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
        "registration_number": r.get("operator_registration_number"),
        "address": r.get("address"),
        "unit": r.get("unit"),
        "postal_code": r.get("postal_code"),
        "property_type": r.get("property_type"),
        "ward_number": r.get("ward_number"),
        "ward_name": r.get("ward_name"),
    }


@safe_tool
async def search_str(query: str, limit: int = 20) -> list[dict]:
    """Full-text search across STR registrations (address, ward, property_type, postal)."""
    d = await _get({"q": query, "limit": limit})
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_str_by_ward(ward_name: str, limit: int = 20) -> list[dict]:
    """List registered STR properties in one Toronto city ward.

    ward_name: e.g. 'Parkdale-High Park', 'Toronto Centre'.
    """
    d = await _get({
        "filters": '{"ward_name":"' + ward_name.replace('"', "'") + '"}',
        "limit": limit,
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_str_by_postal(postal_prefix: str, limit: int = 20) -> list[dict]:
    """List STR properties by 3-character postal-code prefix (FSA).

    postal_prefix: e.g. 'M5V', 'M4A', 'M6K'.
    """
    d = await _get({
        "filters": '{"postal_code":"' + postal_prefix.strip().upper() + '"}',
        "limit": limit,
    })
    return [_proj(r) for r in d.get("records", [])]


@safe_tool
async def get_str_stats() -> dict:
    """Overview counts."""
    d = await _get({"limit": 0})
    return {"portal": "https://open.toronto.ca/dataset/short-term-rentals-registration/",
            "total_registrations": d.get("total"),
            "resource_id": RESOURCE_ID}


if __name__ == "__main__":
    mcp.run()
