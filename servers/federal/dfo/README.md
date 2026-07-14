# dfo-gis

MCP server for DFO (Fisheries and Oceans Canada) Open GIS — 737 published ArcGIS REST services covering fish biodiversity, aquaculture, marine mammals, shipping, oceanography, seals, whales, ADCP currents, aerial surveys, and more.

## Tools

- `search_dfo_services(query)` — search 737 services by name
- `describe_dfo_service(name)` — layers + geometry
- `get_layer_fields(name, layer_id)` — column definitions
- `query_dfo_layer(name, layer_id, where, out_fields, limit)` — SQL-like feature query
- `count_dfo_features(name, layer_id, where)` — count without downloading
- `get_dfo_stats()` — service count
