# mha-opendata

MCP server for [City of Medicine Hat open data](https://opendata.medicinehat.ca). ~40 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_mha_datasets(query, limit)` — title/keyword/description substring
- `get_mha_dataset(id)` — full DCAT metadata + distributions
- `list_recent_mha_datasets(limit)`
- `list_mha_themes()` — themes with counts
- `get_mha_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
