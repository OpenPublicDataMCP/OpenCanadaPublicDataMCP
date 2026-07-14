# sk-opendata

MCP server for [Government of Saskatchewan geohub open data](https://geohub.saskatchewan.ca). ~456 datasets. ArcGIS Hub DCAT feed. No API key.

## Tools

- `search_sk_datasets(query, limit)` — title/keyword/description substring
- `get_sk_dataset(id)` — full DCAT metadata + distributions
- `list_recent_sk_datasets(limit)`
- `list_sk_themes()` — themes with counts
- `get_sk_stats()`

Catalog is cached for 1 hour to avoid re-downloading the 5MB DCAT feed on every call.
