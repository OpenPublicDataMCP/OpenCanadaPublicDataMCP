import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_hydro", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_hydrometric_stats())
    assert r["total_stations"] > 5000

def test_search_ab(mod):
    r = asyncio.run(mod.search_hydrometric_stations(None, "AB", None, True, 5))
    assert isinstance(r, list) and len(r) > 0
    assert all(s["province"] == "AB" for s in r)

def test_search_specific_station(mod):
    r = asyncio.run(mod.search_hydrometric_stations(None, None, "05AA028", False, 1))
    assert r and r[0]["station_number"] == "05AA028"

def test_latest_realtime(mod):
    r = asyncio.run(mod.get_latest_realtime("05AA028", 3))
    assert isinstance(r, list) and len(r) == 3

def test_daily_mean(mod):
    r = asyncio.run(mod.get_daily_mean("05AA028", 2023, 5))
    assert isinstance(r, list)

def test_annual_peaks(mod):
    r = asyncio.run(mod.get_annual_peaks("05AA028", 5))
    assert isinstance(r, list)
