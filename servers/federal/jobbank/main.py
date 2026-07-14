"""Job Bank wages MCP server (Employment and Social Development Canada).

Wraps the Job Bank Wages CKAN datastore at open.canada.ca. ~44k rows
covering wage bands (low / median / average / high, plus Q1 and Q3)
for every NOC 2021 occupation × economic region × province, refreshed
annually. Data source is 2021 Census + Labour Force Survey.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/en/api/action/datastore_search"
WAGES_ID = "9da94d63-b178-4a64-aeb3-b6a3bd721ad2"  # 2025 wages
TIMEOUT = 30.0
UA = {"User-Agent": "jobbank-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("jobbank-wages")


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
    params = {"resource_id": WAGES_ID, **params}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("result", {})


def _wage(r: dict) -> dict:
    return {
        "noc": r.get("NOC_CNP"),
        "occupation": r.get("NOC_Title_eng"),
        "province": r.get("prov"),
        "economic_region_code": r.get("ER_Code_Code_RE"),
        "economic_region": r.get("ER_Name"),
        "low_wage_cad": r.get("Low_Wage_Salaire_Minium"),
        "median_wage_cad": r.get("Median_Wage_Salaire_Median"),
        "average_wage_cad": r.get("Average_Wage_Salaire_Moyen"),
        "high_wage_cad": r.get("High_Wage_Salaire_Maximal"),
        "quartile1_wage_cad": r.get("Quartile1_Wage_Salaire_Quartile1"),
        "quartile3_wage_cad": r.get("Quartile3_Wage_Salaire_Quartile3"),
        "is_annual_rate": r.get("Annual_Wage_Flag_Salaire_annuel") == "1",
        "reference_period": r.get("Reference_Period"),
        "data_source": r.get("Data_Source_E"),
        "revision_date": r.get("Revision_Date_Date_revision"),
    }


@safe_tool
async def get_wages_for_occupation(noc_code: str, province: str | None = None,
                                     limit: int = 30) -> list[dict]:
    """Wage bands for one NOC 2021 occupation across regions.

    noc_code: NOC code, either raw digits ('00010') or full form ('NOC_00010').
      Use lookup_noc_codes() to search occupations by name.
    province: 2-letter code (BC, AB, SK, MB, ON, QC, NB, NS, PE, NL, YT, NT, NU)
      or 'NAT' for national aggregate.
    """
    filt = noc_code if noc_code.startswith("NOC_") else f"NOC_{noc_code}"
    params: dict[str, object] = {"filters": '{"NOC_CNP":"' + filt + '"}', "limit": limit}
    if province:
        params["filters"] = ('{"NOC_CNP":"' + filt + '","prov":"'
                              + province.upper() + '"}')
    d = await _get(params)
    return [_wage(r) for r in d.get("records", [])]


@safe_tool
async def lookup_noc_codes(occupation_query: str, limit: int = 15) -> list[dict]:
    """Search NOC 2021 occupations by title substring.

    Returns unique noc/title pairs currently in the wages dataset.
    """
    d = await _get({"q": occupation_query, "limit": 100})
    seen: set[str] = set()
    out = []
    for r in d.get("records", []):
        noc = r.get("NOC_CNP")
        if not noc or noc in seen:
            continue
        seen.add(noc)
        out.append({"noc": noc, "occupation": r.get("NOC_Title_eng")})
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_wages_by_province(province: str, limit: int = 30) -> list[dict]:
    """Every occupation's wage bands within one province.

    province: 2-letter code. Returns rows across many NOC codes.
    """
    d = await _get({
        "filters": '{"prov":"' + province.upper() + '"}',
        "limit": limit,
    })
    return [_wage(r) for r in d.get("records", [])]


@safe_tool
async def get_jobbank_stats() -> dict:
    """Overview counts + refresh cadence."""
    d = await _get({"limit": 1})
    return {"portal": "https://open.canada.ca/data/",
            "wages_rows_2025": d.get("total"),
            "coverage": "NOC 2021 occupations × economic region × province",
            "source": "2021 Census + Labour Force Survey"}


if __name__ == "__main__":
    mcp.run()
