# abb-opendata

MCP server for [City of Abbotsford open data](https://opendata-abbotsford.hub.arcgis.com). ~184 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_abb_datasets(query, limit)` — title/keyword/description substring
- `get_abb_dataset(id)` — full DCAT metadata + distributions
- `list_recent_abb_datasets(limit)`
- `list_abb_themes()` — themes with counts
- `get_abb_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
