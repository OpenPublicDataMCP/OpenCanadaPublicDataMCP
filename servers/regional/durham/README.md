# durham-opendata

MCP server for [Durham Region open data](https://opendata.durham.ca). ~385 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_durham_datasets(query, limit)` — title/keyword/description substring
- `get_durham_dataset(id)` — full DCAT metadata + distributions
- `list_recent_durham_datasets(limit)`
- `list_durham_themes()` — themes with counts
- `get_durham_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
