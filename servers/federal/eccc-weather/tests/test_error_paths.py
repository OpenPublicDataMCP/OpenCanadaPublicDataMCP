"""Edge-case + error-path tests.

Verify the safe_tool wrapper turns bad inputs / upstream failures into
structured error responses (never a crash).
"""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

import pytest

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("eccc_weather_main", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _has_error(r):
    if isinstance(r, dict):
        return "error" in r
    if isinstance(r, list) and r and isinstance(r[0], dict):
        return "error" in r[0]
    return False


# ── Non-existent identifiers ────────────────────────────────────────────

def test_get_current_weather_bad_city(mod):
    r = asyncio.run(mod.get_current_weather("zz-9999"))
    assert _has_error(r), r


def test_get_forecast_bad_city(mod):
    r = asyncio.run(mod.get_forecast("zz-9999", 2))
    assert _has_error(r), r


def test_get_swob_observation_bad_id(mod):
    r = asyncio.run(mod.get_swob_observation("99999999"))
    assert _has_error(r), r


def test_get_tide_predictions_bad_code(mod):
    r = asyncio.run(mod.get_tide_predictions("99999", 1))
    assert _has_error(r), r


def test_get_water_level_bad_code(mod):
    r = asyncio.run(mod.get_water_level("99999", 1))
    assert _has_error(r), r


def test_get_firewx_current_bad_wmo(mod):
    r = asyncio.run(mod.get_firewx_current(1))
    assert _has_error(r), r


def test_get_grid_carbon_intensity_bad_province(mod):
    r = asyncio.run(mod.get_grid_carbon_intensity("ZZ"))
    assert _has_error(r), r


def test_get_radar_bad_region(mod):
    r = asyncio.run(mod.get_radar_image_url(region="neverland"))
    assert _has_error(r), r


def test_get_hrdps_bad_product(mod):
    r = asyncio.run(mod.get_hrdps_forecast_image_url(region="national", product="pixie-dust"))
    assert _has_error(r), r


def test_get_sea_ice_bad_region(mod):
    r = asyncio.run(mod.get_sea_ice_image_url(region="neverland"))
    assert _has_error(r), r


# ── Non-operating station → get_water_level should error ───────────────

def test_water_level_non_operating_station(mod):
    """Station 02269 is TEMPORARY, not operating. Should error, not crash."""
    r = asyncio.run(mod.get_water_level("02269", 1))
    assert _has_error(r), r


# ── Sea-ice / iceberg out-of-season ─────────────────────────────────────

def test_sea_ice_summer_gulf(mod):
    """Gulf of St. Lawrence has no ice in July → tool returns image URL anyway (WMS is transparent).
    Verify the tool returns a structured URL response, not a crash."""
    r = asyncio.run(mod.get_sea_ice_image_url(region="st_lawrence"))
    assert isinstance(r, dict) and "image_url" in r
