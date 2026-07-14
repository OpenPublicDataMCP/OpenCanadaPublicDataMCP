# kel-opendata

MCP server for [City of Kelowna open data](https://opendata.kelowna.ca). ~283 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_kel_datasets(query, limit)` — title/keyword/description substring
- `get_kel_dataset(id)` — full DCAT metadata + distributions
- `list_recent_kel_datasets(limit)`
- `list_kel_themes()` — themes with counts
- `get_kel_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
