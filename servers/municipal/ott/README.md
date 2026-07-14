# ott-opendata

MCP server for [City of Ottawa open data](https://open.ottawa.ca). ~685 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_ott_datasets(query, limit)` — title/keyword/description substring
- `get_ott_dataset(id)` — full DCAT metadata + distributions
- `list_recent_ott_datasets(limit)`
- `list_ott_themes()` — themes with counts
- `get_ott_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
