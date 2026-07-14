# van-opendata

MCP server for [City of Vancouver open data](https://opendata.vancouver.ca). ~200 datasets. Opendatasoft-based. No API key.

## Tools

- `search_van_datasets(query, limit)` — full-text via Opendatasoft `where=search("…")`
- `get_van_dataset(id)` — metadata + column definitions
- `list_recent_van_datasets(limit)`
- `query_van_dataset(id, where, order)` — ODSQL query for rows
- `get_van_stats()`
