"""AESO (Alberta Electric System Operator) MCP server.

Wraps AESO's public Current Supply/Demand (CSD) CSV report at
ets.aeso.ca. No auth. Refreshes ~every minute.

Tools return: system summary (generation/load/interchange), generation
by fuel type, interchange with neighbours, and per-asset generation
detail across every generator plugged into the Alberta grid.
"""

from __future__ import annotations

import csv
import functools
import io
import time

import httpx
from mcp.server.fastmcp import FastMCP

CSD_URL = "http://ets.aeso.ca/ets_web/ip/Market/Reports/CSDReportServlet"
TIMEOUT = 20.0
UA = {"User-Agent": "aeso-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("aeso-alberta-grid")

_CACHE: dict = {}
_CACHE_TTL = 45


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


async def _fetch_csv() -> list[list[str]]:
    now = time.time()
    if "csv" in _CACHE and now - _CACHE["csv"]["at"] < _CACHE_TTL:
        return _CACHE["csv"]["rows"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(CSD_URL, params={"contentType": "csv"})
        r.raise_for_status()
    rows = list(csv.reader(io.StringIO(r.text)))
    _CACHE["csv"] = {"rows": rows, "at": now}
    return rows


def _parse_sections(rows: list[list[str]]) -> dict[str, list[list[str]]]:
    """Split CSD CSV into named sections. Sections separated by blank lines,
    first cell of each non-empty block is the section marker."""
    sections: dict[str, list[list[str]]] = {}
    current_key: str | None = None
    buf: list[list[str]] = []
    for row in rows:
        if not row or not any(c.strip() for c in row):
            if current_key and buf:
                sections.setdefault(current_key, []).extend(buf)
                buf = []
            current_key = None
            continue
        first = row[0].strip()
        if first.startswith("<center>") or first in ("Current Supply Demand Report",):
            # Marker row — decide the section
            if first.startswith("<center>"):
                lbl = first.replace("<center>", "").replace("<b>", "").replace("</b>", "").replace("</center>", "").strip()
                current_key = lbl.upper()
            continue
        buf.append(row)
    if current_key and buf:
        sections.setdefault(current_key, []).extend(buf)
    return sections


@safe_tool
async def get_grid_summary() -> dict:
    """Alberta-wide totals right now: generation, load, interchange, reserves.

    Refreshes on the AESO side ~every minute; cached 45s here.
    """
    rows = await _fetch_csv()
    ts = None
    summary: dict[str, float] = {}
    for row in rows[:20]:
        if not row:
            continue
        if row[0].startswith("Last Update"):
            ts = row[0].replace("Last Update :", "").strip()
        if len(row) == 2:
            k, v = row[0].strip(), row[1].strip()
            try:
                summary[k] = float(v)
            except ValueError:
                pass
    return {"as_of": ts, "megawatts": summary}


@safe_tool
async def get_generation_by_fuel() -> list[dict]:
    """Generation by fuel-type family (cogen, wind, solar, hydro, storage…) — MW."""
    rows = await _fetch_csv()
    out = []
    fuel_keywords = {"COGENERATION", "WIND", "COMBINED CYCLE", "GAS FIRED STEAM",
                     "SOLAR", "SIMPLE CYCLE", "HYDRO", "OTHER", "ENERGY STORAGE"}
    for row in rows:
        if len(row) >= 4 and row[0].strip().upper() in fuel_keywords:
            try:
                out.append({
                    "fuel": row[0].strip(),
                    "max_capability_mw": float(row[1]),
                    "total_net_generation_mw": float(row[2]),
                    "dispatched_contingency_reserve_mw": float(row[3]),
                })
            except ValueError:
                continue
    return out


@safe_tool
async def get_interchange() -> list[dict]:
    """Real-time interchange (MW) with neighbouring grids."""
    rows = await _fetch_csv()
    out = []
    provinces = {"British Columbia", "Montana", "Saskatchewan"}
    for row in rows:
        if len(row) == 2 and row[0].strip() in provinces:
            try:
                out.append({"neighbour": row[0].strip(), "flow_mw": float(row[1])})
            except ValueError:
                continue
    return out


@safe_tool
async def list_generation_assets(fuel_family: str | None = None,
                                 limit: int = 50) -> list[dict]:
    """Per-generator detail: name, current output MW, capability MW.

    fuel_family: filter to one of: 'simple cycle', 'combined cycle', 'cogeneration',
      'wind', 'solar', 'hydro', 'energy storage', 'other'. Substring match on section header.
    """
    rows = await _fetch_csv()
    sections = _parse_sections(rows)
    q = fuel_family.strip().upper() if fuel_family else None
    out = []
    for section_name, section_rows in sections.items():
        if q and q not in section_name:
            continue
        for row in section_rows:
            if len(row) < 4:
                continue
            if row[0].strip().upper() in ("ASSET", "TOTAL") or row[0].strip().endswith("(TOTAL)"):
                continue
            try:
                out.append({
                    "fuel_section": section_name,
                    "asset": row[0].strip(),
                    "max_capability_mw": float(row[1]),
                    "total_net_generation_mw": float(row[2]),
                    "dcr_mw": float(row[3]),
                })
                if len(out) >= limit:
                    return out
            except ValueError:
                continue
    return out


@safe_tool
async def get_aeso_stats() -> dict:
    """Portal metadata + timestamp of most recent report."""
    rows = await _fetch_csv()
    ts = next((r[0].replace("Last Update :", "").strip() for r in rows if r and r[0].startswith("Last Update")), None)
    return {"portal": "http://ets.aeso.ca", "last_update": ts, "csd_row_count": len(rows)}


if __name__ == "__main__":
    mcp.run()
