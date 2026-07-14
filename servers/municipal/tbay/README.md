# tbay-opendata

MCP server for [City of Thunder Bay open data](https://opendata.thunderbay.ca). ~85 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_tbay_datasets(query, limit)` — title/keyword/description substring
- `get_tbay_dataset(id)` — full DCAT metadata + distributions
- `list_recent_tbay_datasets(limit)`
- `list_tbay_themes()` — themes with counts
- `get_tbay_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
