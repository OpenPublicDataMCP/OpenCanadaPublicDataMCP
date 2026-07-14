# sask-opendata

MCP server for [City of Saskatoon open data](https://opendata.saskatoon.ca). ~19 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_sask_datasets(query, limit)` — title/keyword/description substring
- `get_sask_dataset(id)` — full DCAT metadata + distributions
- `list_recent_sask_datasets(limit)`
- `list_sask_themes()` — themes with counts
- `get_sask_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
