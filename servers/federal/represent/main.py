"""Represent API MCP server — Canadian elected officials by postal code.

Wraps represent.opennorth.ca — free, no auth. Maintained by OpenNorth
non-profit. Covers federal MPs, provincial MLAs/MPPs/MNAs/MPP, and
elected city councillors + mayors, all cross-referenced to postal codes
and electoral district boundaries.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://represent.opennorth.ca"
TIMEOUT = 20.0
UA = {"User-Agent": "represent-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("represent-canada")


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


def _rep(o: dict) -> dict:
    return {
        "name": o.get("name"),
        "elected_office": o.get("elected_office"),
        "party_name": o.get("party_name"),
        "district_name": o.get("district_name"),
        "representative_set_name": o.get("representative_set_name"),
        "email": o.get("email"),
        "url": o.get("url"),
        "photo_url": o.get("photo_url"),
        "offices": o.get("offices"),
    }


# ── Postal-code lookup ─────────────────────────────────────────────────

@safe_tool
async def get_representatives_by_postal_code(postal_code: str) -> dict:
    """All elected representatives (federal + provincial + municipal) whose
    electoral district contains this postal code.

    postal_code: Canadian postal code (e.g. 'K1A 0A9', 'M5V 3A8'). Formatted
    or unformatted both accepted.
    """
    pc = postal_code.replace(" ", "").upper()
    d = await _get(f"/postcodes/{pc}/")
    return {
        "postal_code": d.get("code"),
        "city": d.get("city"),
        "province": d.get("province"),
        "centroid": d.get("centroid"),
        "representatives": [
            _rep(r) for r in (d.get("representatives_centroid") or [])
        ],
    }


# ── Search + browse ────────────────────────────────────────────────────

@safe_tool
async def search_representatives(name: str | None = None,
                                  representative_set: str | None = None,
                                  district: str | None = None,
                                  limit: int = 20) -> list[dict]:
    """Search all representatives across every Canadian government level.

    name: partial name match.
    representative_set: e.g. 'House of Commons', 'Ontario Provincial Parliament',
      'Toronto City Council'.
    district: partial electoral district name.
    """
    params: dict = {"limit": limit}
    if name:
        params["name"] = name
    if representative_set:
        params["representative_set"] = representative_set
    if district:
        params["district_name"] = district
    d = await _get("/representatives/", params)
    return [_rep(o) for o in d.get("objects", [])]


@safe_tool
async def list_representative_sets(limit: int = 30) -> list[dict]:
    """List every legislature + council covered by the API
    (federal, provincial, municipal)."""
    d = await _get("/representative-sets/", {"limit": limit})
    return [{
        "name": s.get("name"),
        "url": s.get("url"),
        "scraperwiki_url": s.get("scraperwiki_url"),
        "boundary_set_name": s.get("boundary_set_name"),
    } for s in d.get("objects", [])]


@safe_tool
async def list_boundary_sets(limit: int = 30) -> list[dict]:
    """List every district-boundary dataset (federal ridings, provincial ridings, city wards)."""
    d = await _get("/boundary-sets/", {"limit": limit})
    return [{
        "name": s.get("name"),
        "url": s.get("url"),
        "count": s.get("count"),
        "authority": s.get("authority"),
    } for s in d.get("objects", [])]


if __name__ == "__main__":
    mcp.run()
