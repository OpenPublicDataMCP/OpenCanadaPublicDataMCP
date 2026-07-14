# ham-opendata

MCP server for [City of Hamilton open data](https://open.hamilton.ca). ~460 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_ham_datasets(query, limit)` — title/keyword/description substring
- `get_ham_dataset(id)` — full DCAT metadata + distributions
- `list_recent_ham_datasets(limit)`
- `list_ham_themes()` — themes with counts
- `get_ham_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
