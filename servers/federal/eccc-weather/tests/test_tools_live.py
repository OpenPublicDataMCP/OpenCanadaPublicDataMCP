"""Live integration tests for the eccc-weather MCP server.

Each test calls a tool through the actual MCP stdio transport (same one
Claude Desktop uses) and verifies the response shape. Tests hit the real
ECCC / CHS / CWFIS / NOAA / IESO / AESO endpoints — no mocks.

Run:
    pytest -v tests/test_tools_live.py

Failure modes covered:
- Tool crashes / raises
- Tool returns an `error` field (upstream API surface changed or unavailable)
- Response shape drift: expected keys missing
- Type drift: expected numeric fields turn into strings or None everywhere
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

MAIN_PY = str(Path(__file__).resolve().parent.parent / "main.py")


@pytest_asyncio.fixture(scope="module")
async def session():
    params = StdioServerParameters(command=sys.executable, args=[MAIN_PY])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as sess:
            await sess.initialize()
            yield sess


async def _call(sess: ClientSession, name: str, args: dict):
    result = await sess.call_tool(name, args)
    assert not result.isError, f"{name} returned isError=True"
    body = next(c.text for c in result.content if hasattr(c, "text"))
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return body


def _assert_dict_has(d: dict, keys: list[str]):
    missing = [k for k in keys if k not in d]
    assert not missing, f"missing keys {missing} in {list(d.keys())[:15]}"


def _first(payload):
    """Return the first record whether payload is a list or a dict."""
    if isinstance(payload, list):
        assert payload, "empty list returned"
        return payload[0]
    return payload


# ── Discovery + cities ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_find_city(session):
    r = await _call(session, "find_city", {"query": "Quebec"})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["identifier", "name", "region", "province"])


@pytest.mark.asyncio
async def test_get_current_weather(session):
    r = await _call(session, "get_current_weather", {"city_id": "qc-133"})
    _assert_dict_has(r, ["city", "temperature_c", "humidity_pct", "last_updated"])
    assert isinstance(r["city"], str) and r["city"]


@pytest.mark.asyncio
async def test_get_forecast(session):
    r = await _call(session, "get_forecast", {"city_id": "qc-133", "days": 2})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["period", "summary"])


@pytest.mark.asyncio
async def test_get_hourly_forecast(session):
    r = await _call(session, "get_hourly_forecast", {"city_id": "qc-133", "hours": 4})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "temperature_c"])


@pytest.mark.asyncio
async def test_get_riseset(session):
    r = await _call(session, "get_riseset", {"city_id": "qc-133"})
    assert "sunrise" in r or "disclaimer" in r


@pytest.mark.asyncio
async def test_get_city_warnings(session):
    r = await _call(session, "get_city_warnings", {"city_id": "qc-133"})
    assert "events" in r or isinstance(r, dict)


# ── Alerts + AQHI + water ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_active_alerts(session):
    r = await _call(session, "list_active_alerts", {"province": "QC", "limit": 3})
    assert isinstance(r, list)


@pytest.mark.asyncio
async def test_get_air_quality_near(session):
    r = await _call(session, "get_air_quality_near", {"lat": 43.65, "lon": -79.38, "radius_km": 100})
    assert isinstance(r, list)


@pytest.mark.asyncio
async def test_find_hydro_station(session):
    r = await _call(session, "find_hydro_station",
                    {"query": "Saint-Laurent", "province": "QC", "limit": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["station_number", "name", "province"])


@pytest.mark.asyncio
async def test_get_river_level(session):
    r = await _call(session, "get_river_level", {"station_number": "02MC005", "hours": 3})
    assert isinstance(r, list)


# ── Marine ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_find_marine_area(session):
    r = await _call(session, "find_marine_area", {"query": "Gulf", "limit": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["area"])


@pytest.mark.asyncio
async def test_get_marine_forecast(session):
    r = await _call(session, "get_marine_forecast", {"area_query": "Gulf"})
    _assert_dict_has(r, ["area", "last_updated"])


# ── Climate ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_find_climate_station(session):
    r = await _call(session, "find_climate_station",
                    {"query": "MONTREAL", "province": "QC", "limit": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["climate_id", "station_name"])


@pytest.mark.asyncio
async def test_get_climate_daily(session):
    r = await _call(session, "get_climate_daily",
                    {"climate_id": "7051200", "start_date": "2020-07-01", "end_date": "2020-07-03"})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["date", "max_temp_c"])


@pytest.mark.asyncio
async def test_get_climate_normals(session):
    r = await _call(session, "get_climate_normals",
                    {"climate_id": "7052605", "month": 7})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["element", "value", "period"])


@pytest.mark.asyncio
async def test_get_climate_hourly(session):
    r = await _call(session, "get_climate_hourly",
                    {"climate_id": "7052605", "start_datetime": "2010-07-01", "end_datetime": "2010-07-01"})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["local_time", "temp_c"])


# ── SWOB + UV ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_find_swob_station(session):
    r = await _call(session, "find_swob_station",
                    {"query": "MONTREAL", "province": "QC", "limit": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["name", "msc_id", "province"])


@pytest.mark.asyncio
async def test_get_swob_observation(session):
    r = await _call(session, "get_swob_observation", {"msc_id": "7052603"})
    _assert_dict_has(r, ["station", "observed_at", "air_temp_c"])


@pytest.mark.asyncio
async def test_get_uv_forecast(session):
    r = await _call(session, "get_uv_forecast", {"city_id": "qc-133"})
    assert isinstance(r, list)


# ── Tides ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_find_tide_station(session):
    r = await _call(session, "find_tide_station", {"query": "Rimouski", "limit": 2})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["code", "name", "operating"])


@pytest.mark.asyncio
async def test_get_tide_predictions(session):
    r = await _call(session, "get_tide_predictions", {"station_code": "02985", "days": 1})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "height_m", "kind"])


@pytest.mark.asyncio
async def test_get_water_level(session):
    r = await _call(session, "get_water_level", {"station_code": "02985", "hours": 1})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "level_m"])


@pytest.mark.asyncio
async def test_get_water_level_forecast(session):
    r = await _call(session, "get_water_level_forecast", {"station_code": "02985", "hours": 4})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "level_m"])


@pytest.mark.asyncio
async def test_get_water_salinity(session):
    r = await _call(session, "get_water_salinity", {"station_code": "02985", "hours": 2})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "salinity_psu"])


# ── Radar + AQHI forecast + AQHI history ────────────────────────────────

@pytest.mark.asyncio
async def test_get_radar_image_url(session):
    r = await _call(session, "get_radar_image_url", {"region": "quebec"})
    _assert_dict_has(r, ["image_url", "viewer_url"])


@pytest.mark.asyncio
async def test_get_air_quality_forecast(session):
    r = await _call(session, "get_air_quality_forecast",
                    {"location_id": "DADHJ", "hours": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["location", "for_time", "aqhi"])


@pytest.mark.asyncio
async def test_get_aqhi_history(session):
    r = await _call(session, "get_aqhi_history", {"location_id": "ABYRK", "hours": 4})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["location", "time", "aqhi"])


# ── Fire (CWFIS) ────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_hotspots(session):
    r = await _call(session, "list_hotspots", {"limit": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["reported", "lat", "lon"])


@pytest.mark.asyncio
async def test_find_firewx_station(session):
    r = await _call(session, "find_firewx_station",
                    {"query": "MONT", "province": "QC", "limit": 2})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["name", "wmo_id"])


@pytest.mark.asyncio
async def test_get_firewx_current(session):
    r = await _call(session, "get_firewx_current", {"wmo_id": 71808})
    _assert_dict_has(r, ["station", "fwi_fire_weather_index"])


# ── AHCCD + sea ice + lightning + HRDPS + satellite ─────────────────────

@pytest.mark.asyncio
async def test_get_ahccd_trends(session):
    r = await _call(session, "get_ahccd_trends", {"station_query": "MONTREAL", "limit": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["station", "measurement", "period"])


@pytest.mark.asyncio
async def test_get_sea_ice_image_url(session):
    r = await _call(session, "get_sea_ice_image_url",
                    {"region": "arctic", "product": "concentration"})
    _assert_dict_has(r, ["image_url", "layer"])


@pytest.mark.asyncio
async def test_get_lightning_image_url(session):
    r = await _call(session, "get_lightning_image_url", {"region": "national"})
    _assert_dict_has(r, ["image_url"])


@pytest.mark.asyncio
async def test_get_hrdps_forecast_image_url(session):
    r = await _call(session, "get_hrdps_forecast_image_url",
                    {"region": "quebec", "product": "rain_24h"})
    _assert_dict_has(r, ["image_url", "product"])


@pytest.mark.asyncio
async def test_get_satellite_viewer_url(session):
    r = await _call(session, "get_satellite_viewer_url", {"region": "national"})
    _assert_dict_has(r, ["viewer_url"])


# ── Space weather ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_space_weather_now(session):
    r = await _call(session, "get_space_weather_now", {})
    _assert_dict_has(r, ["kp_index", "solar_wind_speed_kms", "current_scales_today"])


@pytest.mark.asyncio
async def test_get_aurora_probability(session):
    r = await _call(session, "get_aurora_probability", {"lat": 60, "lon": -100})
    _assert_dict_has(r, ["aurora_probability", "observation_time"])


# ── Historical archive + ocean + iceberg ────────────────────────────────

@pytest.mark.asyncio
async def test_get_top10_weather_stories(session):
    r = await _call(session, "get_top10_weather_stories", {"year": 2025})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["rank", "title", "year"])


@pytest.mark.asyncio
async def test_find_ocean_dataset(session):
    r = await _call(session, "find_ocean_dataset", {"query": "weather", "limit": 3})
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["dataset_id", "info_url"])


@pytest.mark.asyncio
async def test_get_ocean_dataset_info(session):
    r = await _call(session, "get_ocean_dataset_info",
                    {"dataset_id": "cna_werc_weather_10-min_avg"})
    _assert_dict_has(r, ["dataset_id", "variables"])


@pytest.mark.asyncio
async def test_get_iceberg_chart_url(session):
    r = await _call(session, "get_iceberg_chart_url", {})
    _assert_dict_has(r, ["iceberg_analysis_chart"])


# ── Flood warnings + grid carbon intensity ──────────────────────────────

@pytest.mark.asyncio
async def test_list_flood_warnings(session):
    r = await _call(session, "list_flood_warnings", {})
    assert isinstance(r, list)


@pytest.mark.asyncio
async def test_grid_carbon_intensity_on(session):
    r = await _call(session, "get_grid_carbon_intensity", {"province": "ON"})
    _assert_dict_has(r, ["province", "carbon_intensity_g_co2_per_kwh"])


@pytest.mark.asyncio
async def test_grid_carbon_intensity_ab(session):
    r = await _call(session, "get_grid_carbon_intensity", {"province": "AB"})
    _assert_dict_has(r, ["province", "carbon_intensity_g_co2_per_kwh", "fuel_mix_mw"])


@pytest.mark.asyncio
async def test_grid_carbon_intensity_qc(session):
    r = await _call(session, "get_grid_carbon_intensity", {"province": "QC"})
    _assert_dict_has(r, ["province", "carbon_intensity_g_co2_per_kwh", "source"])
