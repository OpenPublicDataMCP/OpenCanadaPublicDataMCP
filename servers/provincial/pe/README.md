# pe-opendata

MCP server for [Province of Prince Edward Island open data](https://data.princeedwardisland.ca). ~94 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_pe_datasets(query, limit)` — title/keyword/description substring
- `get_pe_dataset(id)` — full DCAT metadata + distributions
- `list_recent_pe_datasets(limit)`
- `list_pe_themes()` — themes with counts
- `get_pe_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
