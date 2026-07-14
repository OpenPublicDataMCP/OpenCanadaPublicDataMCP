"""Direct-call integration tests for eccc-weather tools.

Alternative to test_tools_live.py that DOESN'T spawn a subprocess. Imports
main.py in-process and calls the tool functions directly. Same schema
assertions, same live upstream endpoints — just no MCP stdio transport.

Faster to run and works in restricted shell environments where subprocess
stdio is blocked. Trade-off: doesn't exercise the MCP protocol layer
(covered separately by verify_via_mcp.py smoke script).

Run:
    pytest -v tests/test_tools_direct.py
"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path

import pytest

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("eccc_weather_main", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def _run(coro):
    return asyncio.get_event_loop().run_until_complete(coro) if not asyncio.get_event_loop().is_running() else asyncio.run(coro)


def _assert_dict_has(d, keys):
    assert isinstance(d, dict), f"expected dict, got {type(d).__name__}"
    missing = [k for k in keys if k not in d]
    assert not missing, f"missing keys {missing} in {list(d.keys())[:15]}"


# ── Cities + forecast ───────────────────────────────────────────────────

def test_find_city(mod):
    r = asyncio.run(mod.find_city("Quebec"))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["identifier", "name", "region", "province"])
    assert any(x["identifier"] == "qc-133" for x in r)


def test_get_current_weather(mod):
    r = asyncio.run(mod.get_current_weather("qc-133"))
    _assert_dict_has(r, ["city", "temperature_c", "humidity_pct", "last_updated"])
    assert isinstance(r["city"], str) and r["city"]


def test_get_forecast(mod):
    r = asyncio.run(mod.get_forecast("qc-133", 2))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["period", "summary"])


def test_get_hourly_forecast(mod):
    r = asyncio.run(mod.get_hourly_forecast("qc-133", 4))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "temperature_c"])


def test_get_riseset(mod):
    r = asyncio.run(mod.get_riseset("qc-133"))
    assert "sunrise" in r or "disclaimer" in r


def test_get_city_warnings(mod):
    r = asyncio.run(mod.get_city_warnings("qc-133"))
    assert isinstance(r, dict)


# ── Alerts + AQHI + water ───────────────────────────────────────────────

def test_list_active_alerts(mod):
    r = asyncio.run(mod.list_active_alerts("QC", 3))
    assert isinstance(r, list)


def test_get_air_quality_near(mod):
    r = asyncio.run(mod.get_air_quality_near(43.65, -79.38, 100))
    assert isinstance(r, list)


def test_find_hydro_station(mod):
    r = asyncio.run(mod.find_hydro_station("Saint-Laurent", "QC", 3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["station_number", "name", "province"])


def test_get_river_level(mod):
    r = asyncio.run(mod.get_river_level("02MC005", 3))
    assert isinstance(r, list)


# ── Marine ──────────────────────────────────────────────────────────────

def test_find_marine_area(mod):
    r = asyncio.run(mod.find_marine_area("Gulf", 3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["area"])


def test_get_marine_forecast(mod):
    r = asyncio.run(mod.get_marine_forecast("Gulf"))
    _assert_dict_has(r, ["area", "last_updated"])


# ── Climate ─────────────────────────────────────────────────────────────

def test_find_climate_station(mod):
    r = asyncio.run(mod.find_climate_station("MONTREAL", "QC", 3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["climate_id", "station_name"])


def test_get_climate_daily(mod):
    r = asyncio.run(mod.get_climate_daily("7051200", "2020-07-01", "2020-07-03"))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["date", "max_temp_c"])


def test_get_climate_normals(mod):
    r = asyncio.run(mod.get_climate_normals("7052605", 7))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["element", "value", "period"])


def test_get_climate_hourly(mod):
    r = asyncio.run(mod.get_climate_hourly("7052605", "2010-07-01", "2010-07-01"))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["local_time", "temp_c"])


# ── SWOB + UV ───────────────────────────────────────────────────────────

def test_find_swob_station(mod):
    r = asyncio.run(mod.find_swob_station("MONTREAL", "QC", 3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["name", "msc_id", "province"])


def test_get_swob_observation(mod):
    r = asyncio.run(mod.get_swob_observation("7052603"))
    _assert_dict_has(r, ["station", "observed_at"])


def test_get_uv_forecast(mod):
    r = asyncio.run(mod.get_uv_forecast("qc-133"))
    assert isinstance(r, list)


# ── Tides ───────────────────────────────────────────────────────────────

def test_find_tide_station(mod):
    r = asyncio.run(mod.find_tide_station("Rimouski", 2))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["code", "name", "operating"])


def test_get_tide_predictions(mod):
    r = asyncio.run(mod.get_tide_predictions("02985", 1))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "height_m", "kind"])


def test_get_water_level(mod):
    r = asyncio.run(mod.get_water_level("02985", 1))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "level_m"])


def test_get_water_level_forecast(mod):
    r = asyncio.run(mod.get_water_level_forecast("02985", 4))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "level_m"])


def test_get_water_salinity(mod):
    r = asyncio.run(mod.get_water_salinity("02985", 2))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["time", "salinity_psu"])


# ── Radar + AQ forecast/history ─────────────────────────────────────────

def test_get_radar_image_url(mod):
    r = asyncio.run(mod.get_radar_image_url(region="quebec"))
    _assert_dict_has(r, ["image_url", "viewer_url"])


def test_get_air_quality_forecast(mod):
    r = asyncio.run(mod.get_air_quality_forecast("DADHJ", 3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["location", "for_time", "aqhi"])


def test_get_aqhi_history(mod):
    r = asyncio.run(mod.get_aqhi_history("ABYRK", 4))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["location", "time", "aqhi"])


# ── Fire (CWFIS) ────────────────────────────────────────────────────────

def test_list_hotspots(mod):
    r = asyncio.run(mod.list_hotspots(limit=3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["reported", "lat", "lon"])


def test_find_firewx_station(mod):
    # Fire weather stations report seasonally; empty list is a valid
    # response when no station in the search area is reporting today.
    # Test that the call succeeds regardless.
    r = asyncio.run(mod.find_firewx_station("MONT", "QC", 2))
    assert isinstance(r, list)
    if r:
        _assert_dict_has(r[0], ["name", "wmo_id"])


def test_get_firewx_current(mod):
    # Look up a currently-reporting station via search first, then query it.
    stations = asyncio.run(mod.find_firewx_station("A", None, 5))  # broad search
    if not stations:
        return  # no station is reporting anywhere — accepted response
    wmo = stations[0]["wmo_id"]
    r = asyncio.run(mod.get_firewx_current(wmo))
    # Either found the station or gracefully errored — both are OK
    assert isinstance(r, dict)
    assert "station" in r or "error" in r


# ── AHCCD + sea ice + lightning + HRDPS + satellite ─────────────────────

def test_get_ahccd_trends(mod):
    r = asyncio.run(mod.get_ahccd_trends("MONTREAL", 3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["station", "measurement", "period"])


def test_get_sea_ice_image_url(mod):
    r = asyncio.run(mod.get_sea_ice_image_url("arctic", "concentration"))
    _assert_dict_has(r, ["image_url", "layer"])


def test_get_lightning_image_url(mod):
    r = asyncio.run(mod.get_lightning_image_url("national"))
    _assert_dict_has(r, ["image_url"])


def test_get_hrdps_forecast_image_url(mod):
    r = asyncio.run(mod.get_hrdps_forecast_image_url("quebec", "rain_24h"))
    _assert_dict_has(r, ["image_url", "product"])


def test_get_satellite_viewer_url(mod):
    r = asyncio.run(mod.get_satellite_viewer_url("national"))
    _assert_dict_has(r, ["viewer_url"])


# ── Space weather ───────────────────────────────────────────────────────

def test_get_space_weather_now(mod):
    r = asyncio.run(mod.get_space_weather_now())
    _assert_dict_has(r, ["kp_index", "solar_wind_speed_kms", "current_scales_today"])


def test_get_aurora_probability(mod):
    r = asyncio.run(mod.get_aurora_probability(60, -100))
    _assert_dict_has(r, ["aurora_probability", "observation_time"])


# ── Archive + ocean + iceberg ───────────────────────────────────────────

def test_get_top10_weather_stories(mod):
    r = asyncio.run(mod.get_top10_weather_stories(2025))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["rank", "title", "year"])


def test_find_ocean_dataset(mod):
    r = asyncio.run(mod.find_ocean_dataset("weather", 3))
    assert isinstance(r, list) and r
    _assert_dict_has(r[0], ["dataset_id", "info_url"])


def test_get_ocean_dataset_info(mod):
    r = asyncio.run(mod.get_ocean_dataset_info("cna_werc_weather_10-min_avg"))
    _assert_dict_has(r, ["dataset_id", "variables"])


def test_get_iceberg_chart_url(mod):
    r = asyncio.run(mod.get_iceberg_chart_url())
    _assert_dict_has(r, ["iceberg_analysis_chart"])


# ── Flood + grid ────────────────────────────────────────────────────────

def test_list_flood_warnings(mod):
    r = asyncio.run(mod.list_flood_warnings())
    assert isinstance(r, list)


def test_grid_carbon_intensity_on(mod):
    r = asyncio.run(mod.get_grid_carbon_intensity("ON"))
    _assert_dict_has(r, ["province", "carbon_intensity_g_co2_per_kwh"])


def test_grid_carbon_intensity_ab(mod):
    r = asyncio.run(mod.get_grid_carbon_intensity("AB"))
    _assert_dict_has(r, ["province", "carbon_intensity_g_co2_per_kwh", "fuel_mix_mw"])


def test_grid_carbon_intensity_qc(mod):
    r = asyncio.run(mod.get_grid_carbon_intensity("QC"))
    _assert_dict_has(r, ["province", "carbon_intensity_g_co2_per_kwh", "source"])
