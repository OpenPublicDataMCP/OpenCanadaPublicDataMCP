import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_ieso", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_ieso_stats())
    assert r["demand_rows"] > 100
    assert r["latest_hour"]

def test_latest_demand(mod):
    r = asyncio.run(mod.get_latest_demand())
    assert r["ontario_demand_mw"] > 5000

def test_ytd_demand(mod):
    r = asyncio.run(mod.get_hourly_demand_ytd(5))
    assert isinstance(r, list) and len(r) == 5

def test_daily_summary(mod):
    r = asyncio.run(mod.get_daily_demand_summary("2026-01-01"))
    assert r["hours_reported"] == 24
    assert r["ontario_demand_max_mw"] > r["ontario_demand_min_mw"]

def test_fuel_mix(mod):
    r = asyncio.run(mod.get_latest_fuel_mix())
    assert r["total_mw"] > 5000
    assert isinstance(r["fuels"], list) and len(r["fuels"]) >= 3
