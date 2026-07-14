# census-2021

MCP server for Statistics Canada Census 2021 Profile API (SDMX-JSON). No auth.

## Tools

- `list_dataflows(query, limit)` — discover Census dataflows (per-topic datasets)
- `get_dataflow_info(dataflow_id)` — dimensions + attributes of a dataflow
- `get_codelist(codelist_id, limit)` — codelists (geography codes, characteristic codes)

Note: this is a thin wrapper. Full data queries require SDMX knowledge — use `list_dataflows` to find IDs, then use standard SDMX-JSON tooling for data extraction if you need full profiles.
