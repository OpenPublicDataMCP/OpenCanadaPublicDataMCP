"""IESO (Ontario Independent Electricity System Operator) MCP server.

Wraps the public reports server at reports.ieso.ca. No auth.

Tools cover: hourly Ontario demand (CSV, YTD), hourly generation
by fuel type (XML, YTD), and quick summaries of "today" / "latest".
"""

from __future__ import annotations

import csv
import functools
import io
import re
import time

import httpx
from mcp.server.fastmcp import FastMCP

DEMAND_URL = "http://reports.ieso.ca/public/Demand/PUB_Demand.csv"
GEN_URL = "http://reports.ieso.ca/public/GenOutputbyFuelHourly/PUB_GenOutputbyFuelHourly.xml"
TIMEOUT = 30.0
UA = {"User-Agent": "ieso-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("ieso-ontario-grid")

_CACHE: dict = {}
_CACHE_TTL = 300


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


async def _fetch(url: str) -> str:
    now = time.time()
    if url in _CACHE and now - _CACHE[url]["at"] < _CACHE_TTL:
        return _CACHE[url]["text"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url)
        r.raise_for_status()
    _CACHE[url] = {"text": r.text, "at": now}
    return r.text


def _demand_rows(text: str) -> list[dict]:
    lines = [l for l in text.splitlines() if l and not l.startswith("\\\\")]
    reader = csv.DictReader(lines)
    out = []
    for row in reader:
        try:
            out.append({
                "date": row["Date"],
                "hour": int(row["Hour"]),
                "market_demand_mw": int(row["Market Demand"]),
                "ontario_demand_mw": int(row["Ontario Demand"]),
            })
        except (KeyError, ValueError):
            continue
    return out


@safe_tool
async def get_hourly_demand_ytd(limit: int = 24) -> list[dict]:
    """Hourly Ontario demand for the year-to-date (most recent hours first).

    Reports market demand + Ontario demand in MW per hour.
    """
    text = await _fetch(DEMAND_URL)
    rows = _demand_rows(text)
    rows.sort(key=lambda r: (r["date"], r["hour"]), reverse=True)
    return rows[:limit]


@safe_tool
async def get_latest_demand() -> dict:
    """Most recent hour of Ontario grid demand + market demand in MW."""
    text = await _fetch(DEMAND_URL)
    rows = _demand_rows(text)
    if not rows:
        return {"error": "empty demand feed"}
    latest = max(rows, key=lambda r: (r["date"], r["hour"]))
    return latest


@safe_tool
async def get_daily_demand_summary(date: str) -> dict:
    """Full-day (24h) Ontario demand summary for one date.

    date: 'YYYY-MM-DD' (e.g. '2026-01-15'). Must be within the current year.
    Returns min / max / avg / peak-hour.
    """
    text = await _fetch(DEMAND_URL)
    rows = [r for r in _demand_rows(text) if r["date"] == date]
    if not rows:
        return {"error": f"no data for {date} (must be within current year)"}
    on = [r["ontario_demand_mw"] for r in rows]
    peak = max(rows, key=lambda r: r["ontario_demand_mw"])
    return {
        "date": date,
        "hours_reported": len(rows),
        "ontario_demand_min_mw": min(on),
        "ontario_demand_max_mw": max(on),
        "ontario_demand_avg_mw": round(sum(on) / len(on), 1),
        "peak_hour": peak["hour"],
    }


def _gen_by_fuel_days(text: str) -> list[dict]:
    text = re.sub(r'xmlns[^=]*="[^"]*"', "", text)
    text = re.sub(r"\s\w+:\w+=\"[^\"]*\"", "", text)
    import xml.etree.ElementTree as ET
    root = ET.fromstring(text)
    out = []
    for day in root.iter("DailyData"):
        d = day.findtext("Day")
        for hourly in day.iter("HourlyData"):
            h = hourly.findtext("Hour")
            for ft in hourly.iter("FuelTotal"):
                fuel = ft.findtext("Fuel")
                energy = ft.find("EnergyValue")
                if energy is None:
                    continue
                out_val = energy.findtext("Output")
                try:
                    out.append({
                        "date": d,
                        "hour": int(h),
                        "fuel": fuel,
                        "output_mw": int(out_val),
                    })
                except (TypeError, ValueError):
                    continue
    return out


@safe_tool
async def get_generation_by_fuel_ytd(limit: int = 48) -> list[dict]:
    """Hourly generation by fuel type YTD (most recent hours first).

    Fuel types: NUCLEAR, GAS, HYDRO, WIND, SOLAR, BIOFUEL, OTHER.
    """
    text = await _fetch(GEN_URL)
    rows = _gen_by_fuel_days(text)
    rows.sort(key=lambda r: (r["date"], r["hour"]), reverse=True)
    return rows[:limit]


@safe_tool
async def get_latest_fuel_mix() -> dict:
    """Most recent hour's generation broken down by fuel type (MW + share)."""
    text = await _fetch(GEN_URL)
    rows = _gen_by_fuel_days(text)
    if not rows:
        return {"error": "empty generation feed"}
    latest_key = max(rows, key=lambda r: (r["date"], r["hour"]))
    key = (latest_key["date"], latest_key["hour"])
    subset = [r for r in rows if (r["date"], r["hour"]) == key]
    total = sum(r["output_mw"] for r in subset) or 1
    return {
        "date": key[0],
        "hour": key[1],
        "total_mw": total,
        "fuels": [{
            "fuel": r["fuel"],
            "output_mw": r["output_mw"],
            "share_pct": round(100 * r["output_mw"] / total, 1),
        } for r in sorted(subset, key=lambda x: -x["output_mw"])],
    }


@safe_tool
async def get_ieso_stats() -> dict:
    """Report endpoints + latest data timestamp."""
    text = await _fetch(DEMAND_URL)
    rows = _demand_rows(text)
    latest = max(rows, key=lambda r: (r["date"], r["hour"])) if rows else None
    return {
        "portal": "http://reports.ieso.ca",
        "demand_rows": len(rows),
        "latest_hour": f"{latest['date']} H{latest['hour']}" if latest else None,
    }


if __name__ == "__main__":
    mcp.run()
