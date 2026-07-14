"""Canada recalls + safety alerts MCP server.

Wraps the daily-updated Recalls and Safety Alerts open data JSON at
recalls-rappels.canada.ca (Health Canada, CFIA, Transport Canada).
No auth. ~33k historical records + live additions.
"""

from __future__ import annotations

import functools
import time

import httpx
from mcp.server.fastmcp import FastMCP

FEED = "https://recalls-rappels.canada.ca/sites/default/files/opendata-donneesouvertes/HCRSAMOpenData.json"
TIMEOUT = 60.0
UA = {"User-Agent": "canada-recalls-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-recalls")

_CACHE: dict = {}
_CACHE_TTL = 3600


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
    if "data" in _CACHE and now - _CACHE["data"]["at"] < _CACHE_TTL:
        return _CACHE["data"]["records"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(FEED)
        r.raise_for_status()
    records = r.json()
    _CACHE["data"] = {"records": records, "at": now}
    return records


def _proj(r: dict) -> dict:
    return {
        "id": r.get("NID"),
        "title": r.get("Title"),
        "organization": r.get("Organization"),
        "category": r.get("Category"),
        "product": r.get("Product"),
        "issue": r.get("Issue"),
        "recall_class": r.get("Recall class"),
        "last_updated": r.get("Last updated"),
        "url": r.get("URL"),
        "archived": r.get("Archived") == "1",
    }


@safe_tool
async def search_recalls(query: str, organization: str | None = None,
                          include_archived: bool = False,
                          limit: int = 20) -> list[dict]:
    """Full-text search across Canada's recall + safety alert history.

    query: substring against title, product, category, issue.
    organization: filter to 'CFIA' (food), 'HC' (Health Canada), 'TC' (Transport),
      or any other value shown by list_organizations().
    """
    records = await _load()
    q = query.strip().lower()
    org = organization.strip().upper() if organization else None
    out = []
    for r in records:
        if not include_archived and r.get("Archived") == "1":
            continue
        if org and (r.get("Organization") or "").upper() != org:
            continue
        blob = " ".join([r.get("Title") or "", r.get("Product") or "",
                         r.get("Category") or "", r.get("Issue") or ""]).lower()
        if q and q not in blob:
            continue
        out.append(_proj(r))
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_recent_recalls(days: int = 30, organization: str | None = None,
                              limit: int = 20) -> list[dict]:
    """Recall + safety alert records updated within the last `days` days.

    days: rolling window (default 30).
    """
    records = await _load()
    from datetime import datetime, timedelta
    cutoff = (datetime.utcnow() - timedelta(days=days)).date().isoformat()
    org = organization.strip().upper() if organization else None
    out = []
    for r in records:
        if r.get("Archived") == "1":
            continue
        lu = (r.get("Last updated") or "")[:10]
        if lu < cutoff:
            continue
        if org and (r.get("Organization") or "").upper() != org:
            continue
        out.append(_proj(r))
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_recall_by_id(nid: str) -> dict:
    """Fetch one recall by its NID."""
    records = await _load()
    for r in records:
        if r.get("NID") == nid:
            return _proj(r) | {"what_you_should_do": r.get("What you should do")}
    return {"error": f"no recall with NID {nid}"}


@safe_tool
async def list_organizations() -> list[dict]:
    """Every publishing organization + record count."""
    records = await _load()
    counts: dict[str, int] = {}
    for r in records:
        k = r.get("Organization") or "unknown"
        counts[k] = counts.get(k, 0) + 1
    return sorted([{"organization": k, "count": v} for k, v in counts.items()],
                    key=lambda x: -x["count"])


@safe_tool
async def get_recalls_stats() -> dict:
    """Portal-wide counts."""
    records = await _load()
    active = sum(1 for r in records if r.get("Archived") != "1")
    return {
        "portal": "https://recalls-rappels.canada.ca",
        "total_records": len(records),
        "active": active,
        "archived": len(records) - active,
    }


if __name__ == "__main__":
    mcp.run()
