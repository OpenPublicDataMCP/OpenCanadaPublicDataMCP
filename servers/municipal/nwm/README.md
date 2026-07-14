# nwm-opendata

MCP server for [City of New Westminster open data](https://opendata.newwestcity.ca). ~169 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_nwm_datasets(query, limit)` — title/keyword/description substring
- `get_nwm_dataset(id)` — full DCAT metadata + distributions
- `list_recent_nwm_datasets(limit)`
- `list_nwm_themes()` — themes with counts
- `get_nwm_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
