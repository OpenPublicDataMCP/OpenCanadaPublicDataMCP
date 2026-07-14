# king-opendata

MCP server for [City of Kingston open data](https://opendatakingston.cityofkingston.ca). ~407 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_king_datasets(query, limit)` — title/keyword/description substring
- `get_king_dataset(id)` — full DCAT metadata + distributions
- `list_recent_king_datasets(limit)`
- `list_king_themes()` — themes with counts
- `get_king_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
