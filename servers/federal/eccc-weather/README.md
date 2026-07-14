# eccc-weather-mcp

MCP server exposing Environment and Climate Change Canada data. No API key required.

Wraps five collections from [api.weather.gc.ca](https://api.weather.gc.ca) (MSC GeoMet OGC API):
`citypageweather-realtime`, `weather-alerts`, `aqhi-observations-realtime`, `hydrometric-stations`, `hydrometric-realtime`.

## Tools (43)

### Cities — realtime + forecast
| Tool | What it does |
|---|---|
| `find_city(query, limit=10)` | Search Canadian cities by name substring. Returns identifiers for the other city-tools. |
| `get_current_weather(city_id)` | Temperature, condition, wind, humidity, dewpoint, pressure. |
| `get_forecast(city_id, days=5)` | Multi-day narrative forecast (Tonight / Monday / Monday night / …). |
| `get_hourly_forecast(city_id, hours=24)` | Hour-by-hour temp, condition, wind, probability of precipitation. |
| `get_riseset(city_id)` | Sunrise and sunset times (UTC). |
| `get_city_warnings(city_id)` | Warnings/watches/advisories active for that specific city. |

### Alerts, air quality, water
| Tool | What it does |
|---|---|
| `list_active_alerts(province=None, limit=20)` | All active alerts nationwide, optionally filtered by 2-letter province code. |
| `get_air_quality_near(lat, lon, radius_km=50)` | Nearest AQHI (Air Quality Health Index) observations. |
| `find_hydro_station(query, province=None, limit=10)` | Search river-level monitoring stations by name. |
| `get_river_level(station_number, hours=24)` | Recent water level + discharge readings. |

### Marine
| Tool | What it does |
|---|---|
| `find_marine_area(query, limit=10)` | Search marine forecast areas (~200 zones nationwide). |
| `get_marine_forecast(area_query)` | Forecast + warnings for a marine area. |

### Climate history + normals
| Tool | What it does |
|---|---|
| `find_climate_station(query, province=None, limit=10)` | Search ECCC climate stations, returns CLIMATE_IDENTIFIER + data-availability windows. |
| `get_climate_daily(climate_id, start_date, end_date=None)` | Historical daily max/min/mean temp, precip, snow. Dates in YYYY-MM-DD. |
| `get_climate_hourly(climate_id, start_datetime, end_datetime)` | Historical hourly temp, dewpoint, humidity, wind, pressure, weather text. |
| `get_climate_normals(climate_id, month)` | 30-year (1981-2010) normals for a given month. Only for stations with `has_normals=True`. |

### Real-time SWOB observations
| Tool | What it does |
|---|---|
| `find_swob_station(query, province=None, limit=10)` | ~930 automated stations reporting every minute. |
| `get_swob_observation(msc_id)` | Latest minute-obs: temp, humidity, dewpoint, pressure, wetbulb, precip, snow depth. |

### UV
| Tool | What it does |
|---|---|
| `get_uv_forecast(city_id)` | UV index + category (low/moderate/high/very high/extreme) for upcoming daytime periods. |

### Tides + water levels (Canadian Hydrographic Service)
| Tool | What it does |
|---|---|
| `find_tide_station(query, limit=10)` | 1,572 CHS stations along coasts + St. Lawrence + Great Lakes. Returns 5-digit `code`. |
| `get_tide_predictions(station_code, days=2)` | High/low tide events labelled with time + height. Works for all stations (astronomical). |
| `get_water_level(station_code, hours=6)` | Per-minute measured water level. Operating stations only. |

### Radar imagery
| Tool | What it does |
|---|---|
| `get_radar_image_url(region="national", product="rain", city_id=None)` | Returns raw WMS PNG URL + weather.gc.ca interactive viewer URL. Rain (mm/h) or snow (cm/h). |

### Air quality forecast
| Tool | What it does |
|---|---|
| `get_air_quality_forecast(location_id, hours=24)` | Upcoming AQHI forecasts for a station (paired with `get_air_quality_near` for observations). |

### Wildfires + fire weather (CWFIS, NRCan)
| Tool | What it does |
|---|---|
| `list_hotspots(province=None, limit=50)` | Satellite-detected wildfire hotspots in the last 24 hours (Eumetsat, VIIRS, MODIS). |
| `find_firewx_station(query, province=None, limit=10)` | Search 178 fire-weather stations reporting FWI codes daily. |
| `get_firewx_current(wmo_id)` | Current FFMC, DMC, DC, ISI, BUI, FWI, DSR + met conditions. |

### Long-term climate change (AHCCD)
| Tool | What it does |
|---|---|
| `get_ahccd_trends(station_query, limit=20)` | Scientifically adjusted + homogenized 50-100+ year trends in temp, precip, snow, rain per station. IPCC-grade. |

### Sea ice, lightning, model output (WMS image URLs)
| Tool | What it does |
|---|---|
| `get_sea_ice_image_url(region, product)` | Sea-ice concentration or strength from Canadian Ice Service via MSC GeoMet WMS. |
| `get_lightning_image_url(region)` | Real-time lightning flash density (flash/km²/min). |
| `get_hrdps_forecast_image_url(region, product)` | HRDPS model surface accumulations: rain / snow / freezing rain / ice pellets / precip type. |
| `get_satellite_viewer_url(region)` | Link to weather.gc.ca satellite animation viewer (visible / IR / water vapour). |

### Space weather (NOAA SWPC — same source Space Weather Canada uses)
| Tool | What it does |
|---|---|
| `get_space_weather_now()` | Current Kp index, solar wind speed, NOAA R/S/G storm scales. |
| `get_aurora_probability(lat, lon)` | Aurora activity probability 0-100 at a point (NOAA Ovation model). |

### Historical extreme events + ocean + icebergs
| Tool | What it does |
|---|---|
| `get_top10_weather_stories(year)` | ECCC's annual Top 10 Weather Stories (curated by David Phillips). Titles + rank. |
| `find_ocean_dataset(query, limit=10)` | Search CIOOS Atlantic ERDDAP catalogue (~185 datasets). |
| `get_ocean_dataset_info(dataset_id)` | Metadata: title, institution, variables, time coverage. |
| `get_iceberg_chart_url()` | Links to CIS iceberg analysis chart + IIP bulletin (no JSON API). |

### Gap-closing (parity with Norway + UK)
| Tool | What it does |
|---|---|
| `get_water_level_forecast(station_code, hours=24)` | Water level forecast including storm surge (CHS IWLS `wlf` series). Norway parity. |
| `get_water_salinity(station_code, hours=24)` | Salinity readings at CHS stations that have the sensor. |
| `get_aqhi_history(location_id, hours=24)` | Hourly AQHI observation history — Norway air-quality parity. |
| `list_flood_warnings(province=None)` | Active flood-related warnings (river flood, ice jam, storm surge, flash flooding). UK Environment Agency parity. |
| `get_grid_carbon_intensity(province)` | Provincial electricity carbon intensity (gCO2eq/kWh). Real-time for ON (IESO) + AB (AESO); annual-average from ECCC National Inventory Report for the other 11. All 13 provinces + territories. UK National Grid ESO parity. |

## Install (local venv)

```bash
cd servers/federal/eccc-weather
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Run standalone (stdio)

```bash
python main.py
```

The server speaks MCP over stdio — not useful directly, plug it into an MCP client.

## Add to Claude Desktop

Edit your config file:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

Add:

```json
{
  "mcpServers": {
    "eccc-weather": {
      "command": "/absolute/path/to/servers/federal/eccc-weather/.venv/bin/python",
      "args": ["/absolute/path/to/servers/federal/eccc-weather/main.py"]
    }
  }
}
```

Restart Claude Desktop. All 9 tools show up in the tools panel.

## Quick smoke test

Ask Claude anything like:
- *"What's the weather in Vancouver, BC right now?"*
- *"Give me the 3-day forecast for Halifax."*
- *"Any weather warnings active in Quebec?"*
- *"River level for the St. Lawrence at Pointe-des-Cascades over the last 6 hours."*

Each question chains multiple tools automatically.

## Testing

Live integration test suite in `tests/test_tools_live.py` — one test per tool,
each hits the real upstream API through the MCP stdio transport (same one Claude
Desktop uses). Catches upstream schema changes; no mocks.

```bash
pip install -e '.[test]'
pytest -v tests/test_tools_live.py
```

45 tests collected. Run offline-friendly with `-k` to select subsets, or in CI
on a schedule to catch API drift early.

## Notes

- Data source is MSC GeoMet OGC API. The `citypageweather-realtime`, `aqhi-observations-realtime`, and `marineweather-realtime` collections are marked "experimental" upstream but stable in practice.
- `find_city` pulls the full ~200-city site list on each call and filters client-side. Fine for occasional use; cache if it scales up.
- Not all AQHI stations report continuously (Montreal EHHUN was empty at time of writing). Expected.
- Discharge data (`cms`) is populated only for stations that measure flow, not just level.
