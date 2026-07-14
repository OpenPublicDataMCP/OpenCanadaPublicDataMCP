"""Canadian gasoline / fuel prices MCP server.

Wraps three Ontario Gasoline Report CKAN datastores (originally sourced
from NRCan Fuel Focus + Government of Canada weekly fuel survey):
  - Canadian gasoline prices — 12 major cities, weekly + monthly, by tax status
  - International gasoline prices — 6 country comparison
  - Pump price revenue shares — crude oil / refining margin / retail / tax

Fills the fuel-prices gap Norway had.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://data.ontario.ca/api/3/action/datastore_search"
CAN_ID = "29b8098d-ec9e-4958-8771-18dfddd7686f"
INTL_ID = "cae1dd03-1625-4808-a92b-17606d67eb2b"
REV_ID = "fee4930c-5be5-4a72-9222-43960051df21"
TIMEOUT = 20.0
UA = {"User-Agent": "canada-fuel-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-fuel-prices")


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


CANADIAN_CITIES = ["Toronto", "Ottawa", "Thunder Bay", "St. John's, Newfoundland",
                   "Charlottetown", "Halifax", "Saint John, New Brunswick",
                   "Montreal", "Winnipeg", "Regina", "Calgary", "Vancouver"]


@safe_tool
async def get_canadian_gasoline_prices(tax_status: str = "Total",
                                          limit: int = 24) -> list[dict]:
    """Weekly gasoline prices across 12 major Canadian cities (cents/litre).

    tax_status: 'Total' (default, at-the-pump w/ all taxes) | 'Base' (ex-tax) | 'Tax' (tax portion only).
    limit: recent observation count.
    """
    d = await _get(CAN_ID, {
        "filters": '{"Tax Status":"' + tax_status + '"}',
        "limit": limit,
        "sort": "Date desc",
    })
    return d.get("records", [])


@safe_tool
async def get_gasoline_price_history(city: str, limit: int = 52) -> list[dict]:
    """Historical weekly gasoline prices for one Canadian city (recent → older).

    city: verbatim from CANADIAN_CITIES. Use list_canadian_cities() to see.
    """
    d = await _get(CAN_ID, {
        "filters": '{"Tax Status":"Total"}',
        "limit": limit,
        "sort": "Date desc",
    })
    out = []
    for r in d.get("records", []):
        v = r.get(city)
        if v is not None:
            out.append({"date": r.get("Date"), "city": city, "price_cents_per_l": v})
    return out


@safe_tool
async def get_international_gasoline_prices(tax_status: str = "Total",
                                              limit: int = 12) -> list[dict]:
    """Weekly gasoline prices across 6 countries (Canada, USA, UK, Germany,
    France, Japan) in cents/litre CAD equivalent.

    tax_status: 'Total' | 'Base' | 'Tax'."""
    d = await _get(INTL_ID, {
        "filters": '{"Tax Status":"' + tax_status + '"}',
        "limit": limit,
        "sort": "Date desc",
    })
    return d.get("records", [])


@safe_tool
async def get_pump_price_composition(limit: int = 12) -> list[dict]:
    """Breakdown of the retail pump price: crude oil / refining margin /
    retail margin / tax by week."""
    d = await _get(REV_ID, {"limit": limit, "sort": "Date desc"})
    return d.get("records", [])


@safe_tool
async def list_canadian_cities() -> list[str]:
    """List the Canadian cities tracked by the weekly gasoline report."""
    return CANADIAN_CITIES


@safe_tool
async def get_fuel_stats() -> dict:
    """Row counts across the three datastores."""
    can = await _get(CAN_ID, {"limit": 0})
    intl = await _get(INTL_ID, {"limit": 0})
    rev = await _get(REV_ID, {"limit": 0})
    return {
        "portal": "https://data.ontario.ca",
        "source": "NRCan Fuel Focus (rebroadcast by Ontario)",
        "canadian_rows": can.get("total"),
        "international_rows": intl.get("total"),
        "pump_composition_rows": rev.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
