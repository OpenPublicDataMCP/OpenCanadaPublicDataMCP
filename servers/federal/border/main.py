"""CBSA border wait times MCP server.

Wraps cbsa-asfc.gc.ca/bwt-taf/bwt-eng.json — every Canada/US land port
of entry with current commercial + traveller wait time. Updated ~every
5 minutes by CBSA.
"""

from __future__ import annotations

import functools
import time

import httpx
from mcp.server.fastmcp import FastMCP

FEED = "https://www.cbsa-asfc.gc.ca/bwt-taf/bwt-eng.json"
TIMEOUT = 15.0
UA = {"User-Agent": "canada-border-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-border-wait")

_CACHE: dict = {}
_CACHE_TTL = 120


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


async def _load() -> list[dict]:
    now = time.time()
    if "d" in _CACHE and now - _CACHE["d"]["at"] < _CACHE_TTL:
        return _CACHE["d"]["records"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(FEED)
        r.raise_for_status()
        # File starts with UTF-8 BOM + trailing '//mdlmn ...' comment after ]}
        d = r.content.decode("utf-8-sig")
    import json
    end = d.rfind("]}")
    if end >= 0:
        d = d[: end + 2]
    records = json.loads(d).get("waitTimes", [])
    _CACHE["d"] = {"records": records, "at": now}
    return records


def _proj(r: dict) -> dict:
    return {
        "poe_name": r.get("poe-name"),
        "location": r.get("poe-loc"),
        "commercial_status": r.get("poe-comm-status"),
        "commercial_delay_min": r.get("poe-comm-delay"),
        "traveller_status": r.get("poe-trav-status"),
        "traveller_delay_min": r.get("poe-trav-delay"),
        "updated_local": r.get("poe-updated"),
    }


@safe_tool
async def list_ports_of_entry(province_or_state: str | None = None,
                                limit: int = 50) -> list[dict]:
    """List every Canada/US land port of entry with current wait times.

    province_or_state: partial match against location string, e.g. 'NB', 'BC',
      'ON', 'QC', 'WA', 'NY', 'MI'.
    """
    records = await _load()
    if province_or_state:
        q = province_or_state.upper()
        records = [r for r in records if q in (r.get("poe-loc") or "").upper()]
    return [_proj(r) for r in records[:limit]]


@safe_tool
async def get_port_wait(name_substring: str) -> list[dict]:
    """Look up wait times for a specific port of entry by name.

    name_substring: e.g. 'Peace Bridge', 'Lacolle', 'Windsor', 'Douglas'.
    """
    records = await _load()
    q = name_substring.strip().lower()
    return [_proj(r) for r in records
             if q in (r.get("poe-name") or "").lower()]


@safe_tool
async def get_busiest_ports(limit: int = 10, direction: str = "traveller") -> list[dict]:
    """Ports with the longest current wait time.

    direction: 'traveller' (default) or 'commercial'.
    """
    records = await _load()
    key = "poe-trav-delay" if direction.lower().startswith("trav") else "poe-comm-delay"
    def _n(r):
        v = r.get(key)
        return v if isinstance(v, (int, float)) and v >= 0 else -1
    records = [r for r in records if _n(r) > 0]
    records.sort(key=lambda r: -_n(r))
    return [_proj(r) for r in records[:limit]]


@safe_tool
async def get_border_stats() -> dict:
    """Portal summary."""
    records = await _load()
    with_delay = sum(1 for r in records
                     if isinstance(r.get("poe-trav-delay"), (int, float))
                     and r.get("poe-trav-delay") > 0)
    return {
        "portal": "https://www.cbsa-asfc.gc.ca/bwt-taf/",
        "ports_of_entry": len(records),
        "ports_with_traveller_delay_now": with_delay,
    }


if __name__ == "__main__":
    mcp.run()
