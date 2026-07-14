"""Open Government Canada CKAN MCP server.

Wraps https://open.canada.ca/data/api/ — no auth.

CKAN is the underlying platform for open.canada.ca. Provides search over
~47,000 published federal datasets covering every domain (transport, health,
statistics, science, environment, immigration, defense, indigenous
services, proactive disclosure, and more).

Each "dataset" (package) has metadata + one or more downloadable
"resources" (CSV/JSON/XML/etc).
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/api/3/action"
TIMEOUT = 20.0
UA = {"User-Agent": "opencanada-ckan-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("opencanada-ckan")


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


async def _get(path: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{BASE}/{path}", params=params or {})
        r.raise_for_status()
    data = r.json()
    if not data.get("success"):
        return {"error": data.get("error", {}).get("message", "CKAN returned success=false")}
    return data.get("result")


def _summarise_pkg(pkg: dict) -> dict:
    return {
        "id": pkg.get("id"),
        "name": pkg.get("name"),
        "title": pkg.get("title"),
        "organization": (pkg.get("organization") or {}).get("title"),
        "num_resources": len(pkg.get("resources") or []),
        "last_updated": pkg.get("metadata_modified"),
        "url": f"https://open.canada.ca/data/en/dataset/{pkg.get('name')}",
    }


# ── Search + dataset access ─────────────────────────────────────────────

@safe_tool
async def search_datasets(query: str, limit: int = 10) -> list[dict]:
    """Full-text search across ~47,000 Open Government Canada datasets.

    Returns titles + organization + resource count + open.canada.ca URL.
    Use get_dataset for full metadata + resource download links.
    """
    r = await _get("package_search", {"q": query, "rows": limit})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def get_dataset(dataset_id_or_name: str) -> dict:
    """Full metadata for a dataset — description, tags, temporal + geographic
    coverage, license, contact info.

    Accepts either the UUID or the URL-slug name.
    """
    r = await _get("package_show", {"id": dataset_id_or_name})
    if isinstance(r, dict) and "error" in r:
        return r
    return {
        "id": r.get("id"),
        "name": r.get("name"),
        "title": r.get("title"),
        "notes": (r.get("notes") or "")[:1200],
        "organization": (r.get("organization") or {}).get("title"),
        "keywords": (r.get("keywords") or {}).get("en"),
        "topic_category": r.get("topic_category"),
        "temporal_coverage": {
            "start": r.get("time_period_coverage_start"),
            "end": r.get("time_period_coverage_end"),
        },
        "geographic_region_name": r.get("geographic_region_name"),
        "frequency": r.get("frequency"),
        "license_title": r.get("license_title"),
        "created": r.get("metadata_created"),
        "last_updated": r.get("metadata_modified"),
        "url": f"https://open.canada.ca/data/en/dataset/{r.get('name')}",
        "num_resources": len(r.get("resources") or []),
    }


@safe_tool
async def get_dataset_resources(dataset_id_or_name: str) -> list[dict]:
    """Download-able resources for a dataset — file URLs, formats, sizes.

    Returns one entry per resource (CSV / JSON / XML / geojson / API…).
    """
    r = await _get("package_show", {"id": dataset_id_or_name})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [{
        "name": res.get("name"),
        "format": res.get("format"),
        "url": res.get("url"),
        "size_bytes": res.get("size"),
        "created": res.get("created"),
        "last_modified": res.get("last_modified"),
    } for res in r.get("resources", [])]


# ── Discovery ───────────────────────────────────────────────────────────

@safe_tool
async def list_recent_datasets(limit: int = 10) -> list[dict]:
    """Most recently updated datasets across the whole portal.

    Useful for tracking new releases. Note: much of the top is proactive
    disclosure — use search_datasets(query) to narrow to a domain.
    """
    r = await _get("package_search",
                   {"rows": limit, "sort": "metadata_modified desc"})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def list_organizations(query: str | None = None, limit: int = 20) -> list[dict]:
    """List (or search) organizations that publish datasets on the portal.

    ~350 organizations, mostly federal departments + agencies + regulated
    entities. Match on name substring if `query` provided.
    """
    r = await _get("organization_list", {"all_fields": "true"})
    if isinstance(r, dict) and "error" in r:
        return [r]
    q = (query or "").strip().lower()
    out = []
    for o in r:
        name = (o.get("title") or "").lower()
        if not q or q in name or q in (o.get("name") or "").lower():
            out.append({
                "name": o.get("name"),
                "title": o.get("title"),
                "package_count": o.get("package_count"),
            })
            if len(out) >= limit:
                break
    return out


@safe_tool
async def list_datasets_by_organization(organization: str, limit: int = 10) -> list[dict]:
    """Datasets published by a specific organization.

    organization: use the `name` field from list_organizations
    (e.g. `ec` for Environment Canada, `statcan` for Statistics Canada).
    """
    r = await _get("package_search",
                   {"fq": f"organization:{organization}", "rows": limit,
                    "sort": "metadata_modified desc"})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def get_ckan_stats() -> dict:
    """Portal-wide counts: total datasets + total organizations."""
    ds = await _get("package_search", {"rows": 0})
    orgs = await _get("organization_list")
    return {
        "total_datasets": (ds or {}).get("count") if isinstance(ds, dict) else None,
        "total_organizations": len(orgs) if isinstance(orgs, list) else None,
        "portal": "https://open.canada.ca",
    }


# ── Advanced discovery + CSV preview ────────────────────────────────────

@safe_tool
async def search_datasets_advanced(
    query: str = "",
    resource_format: str | None = None,
    organization: str | None = None,
    keyword: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """Filtered search — narrow by resource format, organization, or keyword.

    resource_format: 'CSV', 'JSON', 'XML', 'HTML', 'geojson', 'SHP', 'API'
      (case-insensitive). Filters to datasets that have at least one
      resource of that format.
    organization: use the `name` from list_organizations (e.g. 'ec', 'statcan').
    keyword: substring match against dataset tags/keywords.
    """
    fq_parts = []
    if resource_format:
        fq_parts.append(f'res_format:{resource_format.upper()}')
    if organization:
        fq_parts.append(f'organization:{organization}')
    if keyword:
        fq_parts.append(f'keywords_en:*{keyword.lower()}*')
    params = {"q": query or "*:*", "rows": limit, "sort": "metadata_modified desc"}
    if fq_parts:
        params["fq"] = " AND ".join(fq_parts)
    r = await _get("package_search", params)
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def list_datasets_by_format(resource_format: str, limit: int = 10) -> list[dict]:
    """List datasets that publish at least one resource in a given format.

    resource_format: 'CSV', 'JSON', 'XML', 'HTML', 'geojson', 'SHP', 'API', etc.
    """
    return await search_datasets_advanced(resource_format=resource_format, limit=limit)


@safe_tool
async def list_top_categories(facet: str = "topic_category", limit: int = 20) -> list[dict]:
    """Top values for a facet — with counts.

    facet: 'topic_category' (default), 'organization', or 'res_format'.
    - `topic_category` — ISO 19115 categories (environment, society, economy…)
    - `organization` — top publishers by dataset count
    - `res_format` — most-common resource formats (CSV/JSON/XML/geojson…)

    Use these to see what's actually on the portal and drive follow-up
    search_datasets or list_datasets_by_organization calls.
    """
    if facet not in ("topic_category", "organization", "res_format"):
        return [{"error": f"unknown facet '{facet}'"}]
    params = {"rows": 0, "facet.field": f'["{facet}"]', "facet.limit": limit}
    r = await _get("package_search", params)
    if isinstance(r, dict) and "error" in r:
        return [r]
    facets = (r or {}).get("facets") or (r or {}).get("search_facets") or {}
    values = facets.get(facet) or {}
    if isinstance(values, dict):
        return [{"value": k, "count": v} for k, v in values.items()]
    if isinstance(values, dict) and "items" in values:
        return values["items"][:limit]
    return []


@safe_tool
async def preview_csv_resource(url: str, rows: int = 10) -> dict:
    """Fetch the first N rows of a CSV resource for inspection.

    Streams so it doesn't download the whole file — useful for datasets
    that could be gigabytes. Detects delimiter automatically (`,` `;` `\t`).
    Returns columns + sample rows so an agent can see the schema before
    recommending the dataset.
    """
    import csv
    import io
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}"}
            content_type = r.headers.get("content-type", "")
            buf = bytearray()
            async for chunk in r.aiter_bytes(8192):
                buf.extend(chunk)
                # rough heuristic: stop when we probably have enough lines
                if buf.count(b"\n") >= rows + 5 or len(buf) > 512 * 1024:
                    break
    # Try common encodings
    text = None
    for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            text = bytes(buf).decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        return {"error": "could not decode as text — possibly not CSV",
                "content_type": content_type}
    # Sniff delimiter
    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    all_rows = list(reader)
    if not all_rows:
        return {"error": "no rows parsed", "content_type": content_type}
    header, *data = all_rows
    return {
        "columns": header,
        "num_columns": len(header),
        "sample_rows": data[:rows],
        "delimiter": delim,
        "content_type": content_type,
        "url": url,
    }


# ── More previews + org details + datastore query ───────────────────────

@safe_tool
async def preview_json_resource(url: str, max_bytes: int = 32768) -> dict:
    """Fetch and preview a JSON resource — top-level keys + a summary.

    Streams up to `max_bytes` (default 32 KB) so large files don't blow up.
    Handles both dict-root and list-root JSON.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}"}
            buf = bytearray()
            async for chunk in r.aiter_bytes(4096):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    break
    import json
    text = bytes(buf).decode("utf-8", errors="replace")
    # If truncated we can't reliably parse — return raw preview
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return {"truncated": True, "bytes_seen": len(buf), "raw_preview": text[:2000]}
    if isinstance(parsed, dict):
        return {
            "root_type": "object",
            "top_level_keys": list(parsed.keys())[:30],
            "num_top_keys": len(parsed),
            "sample": {k: (str(v)[:200] if not isinstance(v, (dict, list)) else type(v).__name__)
                       for k, v in list(parsed.items())[:8]},
        }
    if isinstance(parsed, list):
        return {
            "root_type": "array",
            "num_items": len(parsed),
            "sample_items": parsed[:3] if parsed and not isinstance(parsed[0], dict)
                            else [{k: v for k, v in item.items()} for item in parsed[:3]] if parsed else [],
            "first_item_keys": list(parsed[0].keys())[:20] if parsed and isinstance(parsed[0], dict) else None,
        }
    return {"root_type": type(parsed).__name__, "value": parsed}


@safe_tool
async def preview_geojson_resource(url: str, features: int = 3, max_bytes: int = 262144) -> dict:
    """Fetch and preview a GeoJSON FeatureCollection — first N features + schema.

    Streams up to `max_bytes` (default 256 KB). Returns the properties schema
    (all attribute keys), geometry type, and a sample of features.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}"}
            buf = bytearray()
            async for chunk in r.aiter_bytes(8192):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    break
    import json
    text = bytes(buf).decode("utf-8", errors="replace")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return {"truncated": True, "bytes_seen": len(buf),
                "note": "GeoJSON typically bigger than buffer — bump max_bytes."}
    if parsed.get("type") != "FeatureCollection":
        return {"error": f"not a FeatureCollection; type={parsed.get('type')}"}
    feats = parsed.get("features") or []
    geom_types = list({(f.get("geometry") or {}).get("type") for f in feats if f.get("geometry")})
    prop_keys: set = set()
    for f in feats:
        prop_keys.update((f.get("properties") or {}).keys())
    return {
        "num_features": len(feats),
        "geometry_types": geom_types,
        "property_schema": sorted(prop_keys),
        "sample_features": [{
            "geometry_type": (f.get("geometry") or {}).get("type"),
            "properties": f.get("properties"),
        } for f in feats[:features]],
    }


@safe_tool
async def get_organization_details(name: str) -> dict:
    """Full metadata for one organization — description, contact, package count.

    Use the `name` slug from list_organizations (e.g. 'ec', 'statcan', 'nrcan-rncan').
    """
    r = await _get("organization_show", {"id": name, "include_datasets": "false"})
    if isinstance(r, dict) and "error" in r:
        return r
    return {
        "name": r.get("name"),
        "title": r.get("title"),
        "description": (r.get("description") or "")[:2000],
        "package_count": r.get("package_count"),
        "created": r.get("created"),
        "state": r.get("state"),
        "image_display_url": r.get("image_display_url"),
    }


@safe_tool
async def list_recent_by_topic(topic_category: str, limit: int = 10) -> list[dict]:
    """Most recent datasets in an ISO 19115 topic category.

    Category examples: environment, society, economy, health, transport,
    boundaries, geoscientific_information, biota, oceans, planning_cadastre.
    Use list_top_categories("topic_category") to see the full list.
    """
    r = await _get("package_search", {
        "q": "*:*",
        "fq": f"topic_category:{topic_category}",
        "rows": limit,
        "sort": "metadata_modified desc",
    })
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def query_datastore(resource_id: str, limit: int = 10,
                          filters: dict | None = None) -> dict:
    """Query the CKAN datastore for a resource (SQL-like, no auth).

    resource_id: the UUID of a resource that's been ingested into the
      CKAN datastore (many CSV resources auto-ingest). Get it from
      get_dataset_resources.
    limit: rows to return (max ~1000).
    filters: optional exact-match filters, e.g. {"year_annee": 2026}.

    Returns the parsed records + column field definitions.
    """
    import json
    params = {"resource_id": resource_id, "limit": limit}
    if filters:
        params["filters"] = json.dumps(filters)
    r = await _get("datastore_search", params)
    if isinstance(r, dict) and "error" in r:
        return r
    return {
        "resource_id": resource_id,
        "records": r.get("records") or [],
        "fields": [{"name": f.get("id"), "type": f.get("type")}
                   for f in r.get("fields") or []
                   if f.get("id") != "_id"],
        "total_records": r.get("total"),
    }


if __name__ == "__main__":
    mcp.run()
