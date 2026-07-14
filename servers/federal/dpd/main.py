"""Health Canada Drug Product Database (DPD) MCP server.

Wraps health-products.canada.ca/api/drug/ — no auth. Contains every
therapeutic product approved for sale in Canada (~150,000 records
covering human, veterinary, biologic, disinfectant products) with
active ingredients, dosage forms, marketing status, and manufacturers.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://health-products.canada.ca/api/drug"
TIMEOUT = 30.0
UA = {"User-Agent": "hc-dpd-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("hc-dpd")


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


@safe_tool
async def search_drug_by_brand(brand: str, limit: int = 15) -> list[dict]:
    """Search Health Canada approved drug products by brand name.

    Case-insensitive prefix match. Returns DIN + brand + company + last
    updated date. Use get_drug_details with the DIN for more info.
    """
    d = await _get("/drugproduct/", {"brandname": brand, "type": "json"})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [{
        "din": r.get("drug_identification_number"),
        "brand_name": r.get("brand_name"),
        "descriptor": r.get("descriptor") or None,
        "company": r.get("company_name"),
        "class": r.get("class_name"),
        "num_active_ingredients": r.get("number_of_ais"),
        "last_updated": r.get("last_update_date"),
    } for r in d[:limit]]


@safe_tool
async def search_drug_by_active_ingredient(ingredient: str, limit: int = 15) -> list[dict]:
    """Search approved drug products by active ingredient (e.g. 'ibuprofen', 'ozempic')."""
    d = await _get("/drugproduct/", {"ai": ingredient, "type": "json"})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [{
        "din": r.get("drug_identification_number"),
        "brand_name": r.get("brand_name"),
        "company": r.get("company_name"),
        "class": r.get("class_name"),
        "last_updated": r.get("last_update_date"),
    } for r in d[:limit]]


@safe_tool
async def get_drug_by_din(din: str) -> dict:
    """Retrieve a specific drug product by Drug Identification Number (DIN)."""
    d = await _get("/drugproduct/", {"id": din})
    if isinstance(d, dict) and "error" in d:
        return d
    if not d:
        return {"error": f"no drug with DIN '{din}'"}
    r = d[0] if isinstance(d, list) else d
    return {
        "din": r.get("drug_identification_number"),
        "drug_code": r.get("drug_code"),
        "brand_name": r.get("brand_name"),
        "descriptor": r.get("descriptor"),
        "company": r.get("company_name"),
        "class": r.get("class_name"),
        "ai_group_number": r.get("ai_group_no"),
        "num_active_ingredients": r.get("number_of_ais"),
        "last_updated": r.get("last_update_date"),
    }


@safe_tool
async def get_active_ingredients(drug_code: int) -> list[dict]:
    """Active ingredients for a specific drug (by drug_code, not DIN).

    drug_code is the internal DPD code — obtain from search results.
    """
    d = await _get("/activeingredient/", {"id": drug_code})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [{
        "ingredient_name": r.get("ingredient_name"),
        "strength": r.get("strength"),
        "strength_unit": r.get("strength_unit"),
        "dosage_value": r.get("dosage_value"),
        "dosage_unit": r.get("dosage_unit"),
    } for r in d]


@safe_tool
async def get_drug_status(drug_code: int) -> list[dict]:
    """Marketing status history for a drug (Marketed / Approved / Cancelled etc)."""
    d = await _get("/status/", {"id": drug_code})
    if isinstance(d, dict) and "error" in d:
        return [d]
    return [{
        "status": r.get("status"),
        "history_date": r.get("history_date"),
        "original_market_date": r.get("original_market_date"),
        "expiration_date": r.get("expiration_date"),
    } for r in d]


if __name__ == "__main__":
    mcp.run()
