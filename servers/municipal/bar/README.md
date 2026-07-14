# bar-opendata

MCP server for [City of Barrie open data](https://opendata.barrie.ca). ~130 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_bar_datasets(query, limit)` — title/keyword/description substring
- `get_bar_dataset(id)` — full DCAT metadata + distributions
- `list_recent_bar_datasets(limit)`
- `list_bar_themes()` — themes with counts
- `get_bar_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
