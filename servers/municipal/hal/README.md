# hal-opendata

MCP server for [Halifax Regional Municipality open data](https://data-hrm.hub.arcgis.com). ~350 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_hal_datasets(query, limit)` — title/keyword/description substring
- `get_hal_dataset(id)` — full DCAT metadata + distributions
- `list_recent_hal_datasets(limit)`
- `list_hal_themes()` — themes with counts
- `get_hal_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
