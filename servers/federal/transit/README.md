# can-transit

MCP server for Canadian city transit (Toronto TTC, Vancouver TransLink, Calgary Transit) via NextBus/UmoIQ. No auth. Real-time bus + streetcar predictions.

## Tools

- `list_transit_cities()` — supported cities
- `list_routes(city)` — every transit route in a city
- `get_route_stops(city, route_tag)` — stops + directions for one route
- `get_predictions_for_stop(city, stop_id)` — real-time next arrivals
- `get_all_vehicles(city, route_tag)` — live lat/lon + heading of active vehicles
