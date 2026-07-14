"""Statistics Canada Census 2021 Profile API MCP server.

Wraps the SDMX-JSON REST API at api.statcan.gc.ca/census-recensement/
profile/sdmx/rest/. No auth. Provides per-geography (federal, provincial,
CMA, CD, CSD…) profile data for the 2021 Census across dozens of topics
(population, age/sex, families, language, education, income, ethnicity,
housing, immigration, indigenous identity…).
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest"
TIMEOUT = 30.0
UA = {"User-Agent": "census-2021-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("census-2021")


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


async def _get_json(path: str):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers={**UA, "Accept": "application/json"}) as c:
        r = await c.get(f"{BASE}{path}")
        r.raise_for_status()
    return r.json()


@safe_tool
async def list_dataflows(query: str | None = None, limit: int = 20) -> list[dict]:
    """List Census 2021 dataflows (individual datasets in the SDMX registry).

    query: case-insensitive substring against dataflow ID or name.
    Returns dataflow id + English name + version.
    """
    d = await _get_json("/dataflow/all/all/latest")
    q = (query or "").strip().lower()
    refs = d.get("references") or {}
    out = []
    for urn, r in refs.items():
        if not isinstance(r, dict):
            continue
        if "dataflow" not in urn.lower():
            continue
        name = r.get("name") or ""
        rid = r.get("id") or ""
        if q and q not in name.lower() and q not in rid.lower():
            continue
        out.append({
            "id": rid,
            "name": name,
            "version": r.get("version"),
            "agency": r.get("agencyID"),
        })
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_dataflow_info(dataflow_id: str) -> dict:
    """Full metadata for a single dataflow — its dimensions + attributes.

    dataflow_id: e.g. 'DF_CAN', 'DF_RURAL_12100138_SWITCH'. Use
      list_dataflows to discover valid IDs.
    """
    d = await _get_json(f"/dataflow/CA1/{dataflow_id}/latest")
    refs = d.get("references") or {}
    out = {"dataflow_id": dataflow_id, "structures": []}
    for urn, r in refs.items():
        if not isinstance(r, dict):
            continue
        out["structures"].append({
            "type": r.get("class"),
            "id": r.get("id"),
            "name": r.get("name"),
        })
    return out


@safe_tool
async def get_codelist(codelist_id: str, limit: int = 100) -> list[dict]:
    """Fetch a codelist (e.g. geographic codes, demographic characteristic codes).

    codelist_id: e.g. 'CL_GEO' for geographies, 'CL_CHAR' for characteristics.
    """
    d = await _get_json(f"/codelist/CA1/{codelist_id}/latest")
    refs = d.get("references") or {}
    out = []
    for urn, r in refs.items():
        if not isinstance(r, dict) or r.get("class") != "Code":
            continue
        out.append({
            "code": r.get("id"),
            "name": r.get("name"),
        })
        if len(out) >= limit:
            break
    return out


if __name__ == "__main__":
    mcp.run()
