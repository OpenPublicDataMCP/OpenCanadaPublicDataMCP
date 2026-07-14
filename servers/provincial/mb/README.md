# mb-opendata

MCP server for [Government of Manitoba geoportal open data](https://geoportal.gov.mb.ca). ~267 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_mb_datasets(query, limit)` — title/keyword/description substring
- `get_mb_dataset(id)` — full DCAT metadata + distributions
- `list_recent_mb_datasets(limit)`
- `list_mb_themes()` — themes with counts
- `get_mb_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
