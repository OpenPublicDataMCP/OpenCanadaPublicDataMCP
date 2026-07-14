# miss-opendata

MCP server for [City of Mississauga open data](https://data.mississauga.ca). ~319 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_miss_datasets(query, limit)` — title/keyword/description substring
- `get_miss_dataset(id)` — full DCAT metadata + distributions
- `list_recent_miss_datasets(limit)`
- `list_miss_themes()` — themes with counts
- `get_miss_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
