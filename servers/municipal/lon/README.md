# lon-opendata

MCP server for [City of London (Ontario) open data](https://opendata.london.ca). ~232 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_lon_datasets(query, limit)` — title/keyword/description substring
- `get_lon_dataset(id)` — full DCAT metadata + distributions
- `list_recent_lon_datasets(limit)`
- `list_lon_themes()` — themes with counts
- `get_lon_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
