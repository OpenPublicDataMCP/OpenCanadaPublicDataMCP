# pick-opendata

MCP server for [City of Pickering open data](https://opendata.pickering.ca). ~442 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_pick_datasets(query, limit)` — title/keyword/description substring
- `get_pick_dataset(id)` — full DCAT metadata + distributions
- `list_recent_pick_datasets(limit)`
- `list_pick_themes()` — themes with counts
- `get_pick_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
