"""DataBC (BC Data Catalogue) MCP server (CKAN-based).

Wraps https://catalogue.data.gov.bc.ca — ~3,348 datasets, no auth.
"""

from __future__ import annotations

import functools
import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://catalogue.data.gov.bc.ca/api/3/action"
PORTAL_URL = "https://catalogue.data.gov.bc.ca"
TIMEOUT = 20.0
UA = {"User-Agent": "bc-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("bc-databc")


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


async def _get(path, params=None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{BASE}/{path}", params=params or {})
        r.raise_for_status()
    d = r.json()
    if not d.get("success"):
        return {"error": d.get("error", {}).get("message", "portal returned success=false")}
    return d.get("result")


def _summarise(pkg):
    return {
        "id": pkg.get("id"),
        "name": pkg.get("name"),
        "title": pkg.get("title"),
        "organization": (pkg.get("organization") or {}).get("title"),
        "num_resources": len(pkg.get("resources") or []),
        "last_updated": pkg.get("metadata_modified"),
        "url": f"{PORTAL_URL}/data/dataset/{pkg.get('name')}" if "canada.ca" not in PORTAL_URL else f"{PORTAL_URL}/dataset/{pkg.get('name')}",
    }


@safe_tool
async def search_datasets(query: str, limit: int = 10) -> list[dict]:
    """Full-text search across https://catalogue.data.gov.bc.ca (~3,348 datasets)."""
    r = await _get("package_search", {"q": query, "rows": limit})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise(pkg) for pkg in r.get("results", [])]


@safe_tool
async def get_dataset(dataset_id_or_name: str) -> dict:
    """Full metadata for one dataset."""
    r = await _get("package_show", {"id": dataset_id_or_name})
    if isinstance(r, dict) and "error" in r:
        return r
    return {
        "id": r.get("id"),
        "name": r.get("name"),
        "title": r.get("title"),
        "notes": (r.get("notes") or "")[:1200],
        "organization": (r.get("organization") or {}).get("title"),
        "tags": [t.get("name") for t in (r.get("tags") or [])],
        "license_title": r.get("license_title"),
        "created": r.get("metadata_created"),
        "last_updated": r.get("metadata_modified"),
        "num_resources": len(r.get("resources") or []),
    }


@safe_tool
async def get_dataset_resources(dataset_id_or_name: str) -> list[dict]:
    """Download URLs + formats for one dataset."""
    r = await _get("package_show", {"id": dataset_id_or_name})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [{
        "name": res.get("name"),
        "format": res.get("format"),
        "url": res.get("url"),
        "size_bytes": res.get("size"),
        "last_modified": res.get("last_modified"),
    } for res in r.get("resources", [])]


@safe_tool
async def list_organizations(query=None, limit: int = 20) -> list[dict]:
    """List (or search) publishers."""
    r = await _get("organization_list", {"all_fields": "true"})
    if isinstance(r, dict) and "error" in r:
        return [r]
    q = (query or "").strip().lower()
    out = []
    for o in r:
        if not q or q in (o.get("title") or "").lower() or q in (o.get("name") or "").lower():
            out.append({"name": o.get("name"), "title": o.get("title"),
                        "package_count": o.get("package_count")})
            if len(out) >= limit:
                break
    return out


@safe_tool
async def list_datasets_by_organization(organization: str, limit: int = 10) -> list[dict]:
    """Datasets from an organization (use `name` from list_organizations)."""
    r = await _get("package_search",
                   {"fq": f"organization:{organization}", "rows": limit,
                     "sort": "metadata_modified desc"})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise(pkg) for pkg in r.get("results", [])]


@safe_tool
async def list_recent_datasets(limit: int = 10) -> list[dict]:
    """Most recently updated datasets on the portal."""
    r = await _get("package_search",
                   {"rows": limit, "sort": "metadata_modified desc"})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise(pkg) for pkg in r.get("results", [])]


@safe_tool
async def list_top_publishers(limit: int = 15) -> list[dict]:
    """Top publishers by dataset count (facet)."""
    r = await _get("package_search",
                   {"rows": 0, "facet.field": '["organization"]', "facet.limit": limit})
    if isinstance(r, dict) and "error" in r:
        return [r]
    facets = (r or {}).get("facets", {}) or (r or {}).get("search_facets", {})
    orgs = facets.get("organization") or {}
    if isinstance(orgs, dict):
        return [{"organization": k, "dataset_count": v} for k, v in orgs.items()]
    return []


@safe_tool
async def get_stats() -> dict:
    """Portal-wide counts."""
    r = await _get("package_search", {"rows": 0})
    orgs = await _get("organization_list")
    return {
        "total_datasets": r.get("count") if isinstance(r, dict) else None,
        "total_organizations": len(orgs) if isinstance(orgs, list) else None,
        "portal": PORTAL_URL,
    }


if __name__ == "__main__":
    mcp.run()
