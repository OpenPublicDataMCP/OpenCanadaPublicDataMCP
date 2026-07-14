# vic-opendata

MCP server for [City of Victoria open data](https://opendata.victoria.ca). ~502 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_vic_datasets(query, limit)` — title/keyword/description substring
- `get_vic_dataset(id)` — full DCAT metadata + distributions
- `list_recent_vic_datasets(limit)`
- `list_vic_themes()` — themes with counts
- `get_vic_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
