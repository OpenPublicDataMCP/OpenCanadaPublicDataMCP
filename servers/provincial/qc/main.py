"""Données Québec MCP server — first PROVINCIAL data source.

Wraps the CKAN-based Quebec open-data portal at donneesquebec.ca.
~1,600 datasets spanning provincial ministries + Quebec municipalities.

Structurally identical to the federal CKAN portal (both run CKAN) but
different coverage: MTQ transport, MSSS health, MELCCFP environment,
Ville de Montréal (biggest publisher: 24% of the portal), Laval,
Gatineau, Québec City, Trois-Rivières.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://www.donneesquebec.ca/recherche/api/3/action"
TIMEOUT = 20.0
UA = {"User-Agent": "qc-donneesquebec-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("qc-donneesquebec")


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
        return {"error": data.get("error", {}).get("message", "portal returned success=false")}
    return data.get("result")


def _summarise_pkg(pkg: dict) -> dict:
    return {
        "id": pkg.get("id"),
        "name": pkg.get("name"),
        "title": pkg.get("title"),
        "organization": (pkg.get("organization") or {}).get("title"),
        "num_resources": len(pkg.get("resources") or []),
        "last_updated": pkg.get("metadata_modified"),
        "url": f"https://www.donneesquebec.ca/recherche/dataset/{pkg.get('name')}",
    }


# ── Core ────────────────────────────────────────────────────────────────

@safe_tool
async def search_qc_datasets(query: str, limit: int = 10) -> list[dict]:
    """Full-text search across ~1,600 Quebec provincial + municipal datasets."""
    r = await _get("package_search", {"q": query, "rows": limit})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def get_qc_dataset(dataset_id_or_name: str) -> dict:
    """Full metadata for one QC dataset — description, tags, coverage, license."""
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
        "url": f"https://www.donneesquebec.ca/recherche/dataset/{r.get('name')}",
        "num_resources": len(r.get("resources") or []),
    }


@safe_tool
async def get_qc_dataset_resources(dataset_id_or_name: str) -> list[dict]:
    """Download-able resources for a QC dataset."""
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
async def list_qc_organizations(query: str | None = None, limit: int = 20) -> list[dict]:
    """List (or search) organizations. Includes provincial ministries + Quebec cities."""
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
async def list_qc_datasets_by_organization(organization: str, limit: int = 10) -> list[dict]:
    """Datasets from a specific organization (use `name` from list_qc_organizations)."""
    r = await _get("package_search", {
        "fq": f"organization:{organization}", "rows": limit,
        "sort": "metadata_modified desc",
    })
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def list_recent_qc_datasets(limit: int = 10) -> list[dict]:
    """Most recently updated Quebec datasets."""
    r = await _get("package_search", {"rows": limit, "sort": "metadata_modified desc"})
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def list_qc_top_publishers(limit: int = 15) -> list[dict]:
    """Top organizations by dataset count. Ville de Montréal typically leads."""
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
async def get_qc_stats() -> dict:
    """Portal-wide counts."""
    r = await _get("package_search", {"rows": 0})
    orgs = await _get("organization_list")
    return {
        "total_datasets": r.get("count") if isinstance(r, dict) else None,
        "total_organizations": len(orgs) if isinstance(orgs, list) else None,
        "portal": "https://www.donneesquebec.ca",
    }


# ── Advanced search + facets + previews ─────────────────────────────────

@safe_tool
async def search_qc_advanced(
    query: str = "",
    resource_format: str | None = None,
    organization: str | None = None,
    tag: str | None = None,
    limit: int = 10,
) -> list[dict]:
    """Filtered QC dataset search by resource format / organization / tag.

    resource_format: 'CSV', 'GeoJSON', 'SHP', 'KML', 'GPKG', 'PDF', 'XLSX', 'HTML'
    organization: name slug from list_qc_organizations
    tag: e.g. 'Transport', 'Eau', 'Aménagement'
    """
    fq_parts = []
    if resource_format:
        fq_parts.append(f'res_format:{resource_format}')
    if organization:
        fq_parts.append(f'organization:{organization}')
    if tag:
        fq_parts.append(f'tags:"{tag}"')
    params = {"q": query or "*:*", "rows": limit, "sort": "metadata_modified desc"}
    if fq_parts:
        params["fq"] = " AND ".join(fq_parts)
    r = await _get("package_search", params)
    if isinstance(r, dict) and "error" in r:
        return [r]
    return [_summarise_pkg(pkg) for pkg in r.get("results", [])]


@safe_tool
async def list_qc_datasets_by_format(resource_format: str, limit: int = 10) -> list[dict]:
    """List QC datasets that publish at least one resource in a given format."""
    return await search_qc_advanced(resource_format=resource_format, limit=limit)


@safe_tool
async def list_qc_top_categories(facet: str = "res_format", limit: int = 15) -> list[dict]:
    """Top values for a facet on the QC portal.

    facet: 'organization', 'res_format', 'tags', or 'license_id'.
    """
    if facet not in ("organization", "res_format", "tags", "license_id"):
        return [{"error": f"unknown facet '{facet}'"}]
    r = await _get("package_search",
                   {"rows": 0, "facet.field": f'["{facet}"]', "facet.limit": limit})
    if isinstance(r, dict) and "error" in r:
        return [r]
    facets = (r or {}).get("facets", {}) or (r or {}).get("search_facets", {})
    values = facets.get(facet) or {}
    if isinstance(values, dict):
        return [{"value": k, "count": v} for k, v in values.items()]
    return []


@safe_tool
async def preview_qc_csv_resource(url: str, rows: int = 10) -> dict:
    """Fetch the first N rows of a CSV resource from donneesquebec.ca.

    Streams (doesn't download whole file), auto-detects delimiter + encoding.
    """
    import csv, io
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}"}
            content_type = r.headers.get("content-type", "")
            buf = bytearray()
            async for chunk in r.aiter_bytes(8192):
                buf.extend(chunk)
                if buf.count(b"\n") >= rows + 5 or len(buf) > 512 * 1024:
                    break
    text = None
    for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
        try:
            text = bytes(buf).decode(enc); break
        except UnicodeDecodeError:
            continue
    if text is None:
        return {"error": "could not decode as text", "content_type": content_type}
    try:
        delim = csv.Sniffer().sniff(text[:2048], delimiters=",;\t|").delimiter
    except csv.Error:
        delim = ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    all_rows = list(reader)
    if not all_rows:
        return {"error": "no rows parsed"}
    header, *data = all_rows
    return {"columns": header, "num_columns": len(header),
            "sample_rows": data[:rows], "delimiter": delim,
            "content_type": content_type, "url": url}


@safe_tool
async def preview_qc_json_resource(url: str, max_bytes: int = 32768) -> dict:
    """Fetch and preview a JSON resource — top-level keys or first array items."""
    import json
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}"}
            buf = bytearray()
            async for chunk in r.aiter_bytes(4096):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    break
    text = bytes(buf).decode("utf-8", errors="replace")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return {"truncated": True, "bytes_seen": len(buf), "raw_preview": text[:2000]}
    if isinstance(parsed, dict):
        return {"root_type": "object",
                "top_level_keys": list(parsed.keys())[:30],
                "num_top_keys": len(parsed)}
    if isinstance(parsed, list):
        return {"root_type": "array", "num_items": len(parsed),
                "sample_items": parsed[:3],
                "first_item_keys": list(parsed[0].keys())[:20]
                                   if parsed and isinstance(parsed[0], dict) else None}
    return {"root_type": type(parsed).__name__, "value": parsed}


@safe_tool
async def preview_qc_geojson_resource(url: str, features: int = 3, max_bytes: int = 262144) -> dict:
    """Preview a GeoJSON FeatureCollection — geometry types + property schema + sample features."""
    import json
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        async with c.stream("GET", url) as r:
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}"}
            buf = bytearray()
            async for chunk in r.aiter_bytes(8192):
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    break
    try:
        parsed = json.loads(bytes(buf).decode("utf-8", errors="replace"))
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
    return {"num_features": len(feats), "geometry_types": geom_types,
            "property_schema": sorted(prop_keys),
            "sample_features": [{"geometry_type": (f.get("geometry") or {}).get("type"),
                                 "properties": f.get("properties")}
                                for f in feats[:features]]}


@safe_tool
async def get_qc_organization_details(name: str) -> dict:
    """Full metadata for one QC organization — description, package count, contact.

    Use the `name` slug (e.g. 'ville-de-montreal', 'mtq', 'msss').
    """
    r = await _get("organization_show", {"id": name, "include_datasets": "false"})
    if isinstance(r, dict) and "error" in r:
        return r
    return {"name": r.get("name"), "title": r.get("title"),
            "description": (r.get("description") or "")[:2000],
            "package_count": r.get("package_count"),
            "created": r.get("created"), "state": r.get("state"),
            "image_display_url": r.get("image_display_url")}


@safe_tool
async def query_qc_datastore(resource_id: str, limit: int = 10,
                              filters: dict | None = None) -> dict:
    """Query the CKAN datastore for a QC resource.

    resource_id: UUID from get_qc_dataset_resources.
    filters: optional exact-match filters, e.g. {"annee": 2024}.
    """
    import json
    params = {"resource_id": resource_id, "limit": limit}
    if filters:
        params["filters"] = json.dumps(filters)
    r = await _get("datastore_search", params)
    if isinstance(r, dict) and "error" in r:
        return r
    return {"resource_id": resource_id,
            "records": r.get("records") or [],
            "fields": [{"name": f.get("id"), "type": f.get("type")}
                       for f in r.get("fields") or [] if f.get("id") != "_id"],
            "total_records": r.get("total")}


_QC_DOMAIN_TAGS = {
    "transport": "Transport",
    "environment": "Environnement",
    "environnement": "Environnement",
    "water": "Eau",
    "eau": "Eau",
    "health": "Santé",
    "santé": "Santé",
    "planning": "Aménagement",
    "aménagement": "Aménagement",
    "education": "Éducation",
    "économie": "Économie",
    "economy": "Économie",
    "energy": "Énergie",
    "énergie": "Énergie",
}


@safe_tool
async def search_qc_by_domain(domain: str, limit: int = 10) -> list[dict]:
    """Shortcut search by common Quebec data domain.

    domain: transport, environnement (or environment), eau (water), santé
    (health), aménagement (planning), éducation (education), énergie
    (energy), économie (economy).

    Maps to the standard tag used on the QC portal.
    """
    key = domain.strip().lower()
    tag = _QC_DOMAIN_TAGS.get(key)
    if not tag:
        return [{"error": f"unknown domain '{domain}'; known: {sorted(set(_QC_DOMAIN_TAGS))}"}]
    return await search_qc_advanced(tag=tag, limit=limit)


if __name__ == "__main__":
    mcp.run()
