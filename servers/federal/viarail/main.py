"""VIA Rail Canada — live train tracking MCP server.

Wraps tsimobile.viarail.ca/data/allData.json — the public JSON feed
that powers VIA Rail's live train tracker. Every active train run
across Canada with per-station scheduled + estimated times, delays,
and alerts. Fills the national-rail gap.
"""

from __future__ import annotations

import functools
import time

import httpx
from mcp.server.fastmcp import FastMCP

FEED = "https://tsimobile.viarail.ca/data/allData.json"
TIMEOUT = 20.0
UA = {"User-Agent": "viarail-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("viarail")

_CACHE: dict = {}
_CACHE_TTL = 60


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


async def _load() -> dict:
    now = time.time()
    if "d" in _CACHE and now - _CACHE["d"]["at"] < _CACHE_TTL:
        return _CACHE["d"]["data"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(FEED)
        r.raise_for_status()
    d = r.json()
    _CACHE["d"] = {"data": d, "at": now}
    return d


def _train_summary(key: str, train: dict) -> dict:
    times = train.get("times", []) or []
    from_stop = train.get("from") or (times[0].get("station") if times else None)
    to_stop = train.get("to") or (times[-1].get("station") if times else None)
    # Current delay: worst diffMin across not-yet-arrived stops
    late = [t.get("diffMin") for t in times
            if isinstance(t.get("diffMin"), (int, float)) and t.get("eta") != "ARR"]
    max_delay = max(late, default=None)
    return {
        "train": key,
        "from_station": from_stop,
        "to_station": to_stop,
        "departed": train.get("departed"),
        "arrived": train.get("arrived"),
        "num_stops": len(times),
        "max_current_delay_min": max_delay,
        "num_alerts": len(train.get("alerts") or []),
    }


@safe_tool
async def list_active_trains(limit: int = 30) -> list[dict]:
    """Every active VIA Rail train run tracked by the live feed."""
    d = await _load()
    out = []
    for k, tr in list(d.items())[:limit]:
        out.append(_train_summary(k, tr))
    return out


@safe_tool
async def get_train_detail(train_id: str) -> dict:
    """Full train detail including every station along the route.

    train_id: e.g. '1 (07-06)' — from list_active_trains.
    """
    d = await _load()
    tr = d.get(train_id)
    if not tr:
        # tolerate case-insensitive lookup by train number
        for k, v in d.items():
            if train_id.strip() in k:
                tr = v
                train_id = k
                break
    if not tr:
        return {"error": f"no active train matching '{train_id}'"}
    return _train_summary(train_id, tr) | {
        "alerts": [{"header": (a.get("header") or {}).get("en"),
                     "description": (a.get("description") or {}).get("en")}
                    for a in (tr.get("alerts") or [])],
        "stops": [{
            "station": s.get("station"),
            "code": s.get("code"),
            "scheduled": s.get("scheduled"),
            "estimated": s.get("estimated"),
            "delay_min": s.get("diffMin"),
            "delay_grade": s.get("diff"),
            "eta": s.get("eta"),
        } for s in (tr.get("times") or [])],
    }


@safe_tool
async def get_delayed_trains(threshold_min: int = 15, limit: int = 30) -> list[dict]:
    """Trains currently running behind schedule.

    threshold_min: minimum delay (minutes) to include.
    """
    d = await _load()
    out = []
    for k, tr in d.items():
        summary = _train_summary(k, tr)
        delay = summary.get("max_current_delay_min")
        if isinstance(delay, (int, float)) and delay >= threshold_min:
            out.append(summary)
    out.sort(key=lambda x: -(x.get("max_current_delay_min") or 0))
    return out[:limit]


@safe_tool
async def get_trains_between(from_station: str, to_station: str,
                                limit: int = 15) -> list[dict]:
    """Currently-active trains that touch both stations.

    Station names are case-insensitive substrings (e.g. 'Toronto',
    'Ottawa', 'Montréal', 'Vancouver').
    """
    d = await _load()
    a = from_station.strip().lower()
    b = to_station.strip().lower()
    out = []
    for k, tr in d.items():
        stops = [s.get("station", "").lower() for s in (tr.get("times") or [])]
        if any(a in s for s in stops) and any(b in s for s in stops):
            out.append(_train_summary(k, tr))
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_viarail_stats() -> dict:
    """Overview counts."""
    d = await _load()
    total_trains = len(d)
    delayed = 0
    for tr in d.values():
        s = _train_summary("", tr)
        if isinstance(s.get("max_current_delay_min"), (int, float)) \
           and s["max_current_delay_min"] >= 10:
            delayed += 1
    return {
        "portal": FEED,
        "active_trains": total_trains,
        "trains_over_10min_late": delayed,
    }


if __name__ == "__main__":
    mcp.run()
