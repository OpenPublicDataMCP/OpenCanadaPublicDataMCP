"""Corporations Canada MCP server.

Wraps the public API at ised-isde.canada.ca/cc/api/v2 — every federally
incorporated business, not-for-profit corporation, and cooperative in
Canada. No auth. Analogous to Norway's Brønnøysund and UK's Companies
House.

Search by name, look up by corporation number (CBN), fetch registered
offices + directors + document filings.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://ised-isde.canada.ca/cc/api/v2"
TIMEOUT = 30.0
UA = {"User-Agent": "corporations-canada-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("corporations-canada")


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


async def _get(path: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{BASE}{path}", params=params or {})
        r.raise_for_status()
    return r.json()


def _corp(c: dict) -> dict:
    off = c.get("registeredOffice") or {}
    return {
        "corp_number": c.get("number"),
        "business_number": c.get("bn"),
        "names": (c.get("name") or {}).get("versions"),
        "status": (c.get("status") or {}).get("statusCode"),
        "act": ((c.get("legislation") or {}).get("actAbbreviations") or {}).get("en"),
        "act_short_title": (((c.get("legislation") or {}).get("actCitation") or {}).get("shortTitles") or {}).get("en"),
        "effective_date": (c.get("legislation") or {}).get("effectiveDate"),
        "registered_office_city": off.get("city"),
        "registered_office_province": off.get("subdivisionCode"),
        "registered_office_postal_code": off.get("postalCode"),
        "registered_office_country": off.get("countryCode"),
    }


@safe_tool
async def search_corporations_by_name(name: str, limit: int = 20) -> list[dict]:
    """Search federally-incorporated Canadian corporations by name.

    name: partial name (case-insensitive). Matches any registered name version
    (English or French) or predecessor name.
    """
    d = await _get("/corporations", {"name": name, "limit": limit})
    return [_corp(c) for c in (d.get("_embedded") or {}).get("corporations", [])]


@safe_tool
async def get_corporation(corp_number: int) -> dict:
    """Fetch a single corporation by its corporation number (CBN)."""
    d = await _get(f"/corporations/{corp_number}")
    return _corp(d)


@safe_tool
async def get_corporation_directors(corp_number: int) -> list[dict]:
    """List directors currently on file for a corporation."""
    d = await _get(f"/corporations/{corp_number}/directors")
    return [{
        "given_names": (dir_.get("givenNames") or ""),
        "surname": (dir_.get("surname") or ""),
        "address_city": ((dir_.get("residenceAddress") or {}).get("city")),
        "address_country": ((dir_.get("residenceAddress") or {}).get("countryCode")),
        "role_start_date": dir_.get("startDate"),
    } for dir_ in (d.get("_embedded") or {}).get("directors", [])]


@safe_tool
async def get_corporation_registered_offices(corp_number: int) -> list[dict]:
    """Registered-office history for a corporation."""
    d = await _get(f"/corporations/{corp_number}/registered-offices")
    return [{
        "line1": o.get("line1"),
        "city": o.get("city"),
        "province": o.get("subdivisionCode"),
        "postal_code": o.get("postalCode"),
        "country": o.get("countryCode"),
        "effective_date": o.get("effectiveDate"),
    } for o in (d.get("_embedded") or {}).get("registeredOffices", [])]


@safe_tool
async def get_corporation_documents(corp_number: int, limit: int = 20) -> list[dict]:
    """Public document filings for a corporation."""
    d = await _get(f"/corporations/{corp_number}/documents", {"limit": limit})
    return [{
        "document_type": d_.get("documentType"),
        "type_description": (d_.get("descriptions") or {}).get("en"),
        "filed_date": d_.get("filedDate"),
    } for d_ in (d.get("_embedded") or {}).get("documents", [])]


@safe_tool
async def get_corporations_stats() -> dict:
    """Portal-level info."""
    return {"portal": BASE, "auth": "none",
            "note": "Federally incorporated bodies only — provincial ones "
                    "are held by each province's own registry."}


if __name__ == "__main__":
    mcp.run()
