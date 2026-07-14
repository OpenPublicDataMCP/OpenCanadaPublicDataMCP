# quakes-canada

MCP server for Canadian earthquakes via the USGS Earthquake Hazards Program feed (which includes Canadian events reported through NRCan's Canadian Hazards Information Service partnership). No auth.

## Tools

| Tool | What it does |
|---|---|
| `list_canadian_earthquakes(period, min_magnitude, limit)` | Recent quakes with epicenters inside Canada |
| `list_significant_earthquakes(period, limit)` | USGS's significance-weighted feed |
| `earthquakes_near(lat, lon, radius_km, period, limit)` | Spatial filter |
| `get_earthquake_stats(period)` | Counts by magnitude band |

`period` is one of `hour`, `day`, `week`, `month`. Feeds cached in memory for 5 minutes.
