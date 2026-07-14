# bur-opendata

MCP server for [City of Burnaby open data](https://opendata-burnaby.hub.arcgis.com). ~74 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_bur_datasets(query, limit)` — title/keyword/description substring
- `get_bur_dataset(id)` — full DCAT metadata + distributions
- `list_recent_bur_datasets(limit)`
- `list_bur_themes()` — themes with counts
- `get_bur_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
