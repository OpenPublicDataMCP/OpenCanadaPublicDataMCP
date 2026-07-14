"""Province of Prince Edward Island open data MCP server (ArcGIS Hub DCAT-based).

Wraps data.princeedwardisland.ca via the ArcGIS Hub DCAT-US 1.1 feed.
~94 datasets. Different from CKAN/Socrata/Opendatasoft — DCAT is a
static catalog dump loaded once and filtered client-side.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

FEED_URL = "https://data.princeedwardisland.ca/api/feed/dcat-us/1.1"
PORTAL_URL = "https://data.princeedwardisland.ca"
TIMEOUT = 30.0
UA = {"User-Agent": "pe-opendata-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("pe-opendata")

# Simple in-memory cache — the DCAT feed is ~5MB, refetching for every call
# would be wasteful. Cache for 1 hour.
_CACHE = {"datasets": None, "fetched_at": 0.0}
_CACHE_TTL_SECONDS = 3600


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


async def _catalog() -> list[dict]:
    import time
    now = time.time()
    if _CACHE["datasets"] is not None and now - _CACHE["fetched_at"] < _CACHE_TTL_SECONDS:
        return _CACHE["datasets"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(FEED_URL)
        r.raise_for_status()
    d = r.json()
    _CACHE["datasets"] = d.get("dataset") or []
    _CACHE["fetched_at"] = now
    return _CACHE["datasets"]


def _summarise(ds: dict) -> dict:
    dist = ds.get("distribution") or []
    return {
        "id": ds.get("identifier"),
        "title": ds.get("title"),
        "keywords": ds.get("keyword") or [],
        "themes": ds.get("theme") or [],
        "publisher": (ds.get("publisher") or {}).get("name"),
        "last_updated": ds.get("modified"),
        "num_distributions": len(dist),
        "url": ds.get("landingPage"),
    }


@safe_tool
async def search_pe_datasets(query: str, limit: int = 10) -> list[dict]:
    """Full-text search across ~94 Prince Edward Island DCAT datasets (title/keyword/description)."""
    q = (query or "").strip().lower()
    catalog = await _catalog()
    out = []
    for ds in catalog:
        haystack = " ".join([
            ds.get("title") or "",
            ds.get("description") or "",
            " ".join(ds.get("keyword") or []),
        ]).lower()
        if not q or q in haystack:
            out.append(_summarise(ds))
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_pe_dataset(dataset_id: str) -> dict:
    """Full DCAT metadata for one Prince Edward Island dataset."""
    catalog = await _catalog()
    for ds in catalog:
        if ds.get("identifier") == dataset_id:
            return _summarise(ds) | {
                "description": (ds.get("description") or "")[:1200],
                "distributions": [{
                    "title": dist.get("title"),
                    "format": dist.get("format") or dist.get("mediaType"),
                    "url": dist.get("downloadURL") or dist.get("accessURL"),
                } for dist in (ds.get("distribution") or [])],
                "spatial": ds.get("spatial"),
                "license": ds.get("license"),
                "issued": ds.get("issued"),
                "contact": (ds.get("contactPoint") or {}).get("fn"),
            }
    return {"error": f"no dataset with identifier '{dataset_id}'"}


@safe_tool
async def list_recent_pe_datasets(limit: int = 10) -> list[dict]:
    """Most recently modified Prince Edward Island datasets."""
    catalog = await _catalog()
    ranked = sorted(catalog, key=lambda ds: ds.get("modified", ""), reverse=True)
    return [_summarise(ds) for ds in ranked[:limit]]


@safe_tool
async def list_pe_themes() -> list[dict]:
    """Themes used in the Prince Edward Island catalog with dataset counts."""
    catalog = await _catalog()
    counts: dict[str, int] = {}
    for ds in catalog:
        for t in ds.get("theme") or []:
            counts[t] = counts.get(t, 0) + 1
    return [{"theme": k, "count": v} for k, v in sorted(counts.items(), key=lambda x: -x[1])]


@safe_tool
async def get_pe_stats() -> dict:
    """Portal-wide counts."""
    catalog = await _catalog()
    return {
        "total_datasets": len(catalog),
        "portal": PORTAL_URL,
    }


if __name__ == "__main__":
    mcp.run()
