# ircc-processing-times

MCP server for IRCC processing times (visa, study, work, citizenship, refugees, etc). No auth. Refreshed by IRCC as new estimates are published.

## Tools

- `list_application_types()` — categories covered
- `get_processing_times(application_type)` — full data for one category
- `get_processing_time_by_country(application_type, country)`
- `list_countries()` — countries the feed recognises
