import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_climate", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_climate_stats())
    assert r["climate_stations"] > 5000
    assert r["daily_records"] > 1000000

def test_search_stations_qc(mod):
    r = asyncio.run(mod.search_climate_stations(None, "QC", None, 3))
    assert isinstance(r, list) and len(r) == 3
    assert all(s["province"] == "QC" for s in r)

def test_search_specific_id(mod):
    r = asyncio.run(mod.search_climate_stations(None, None, "1066202", 1))
    assert r and r[0]["climate_id"] == "1066202"

def test_daily(mod):
    r = asyncio.run(mod.get_climate_daily("1066202", "1988-10-01", "1988-10-31", 10))
    assert isinstance(r, list) and len(r) >= 5
    assert any(row.get("max_temp_c") is not None for row in r)

def test_monthly(mod):
    r = asyncio.run(mod.get_climate_monthly("1066202", 1988, 12))
    assert isinstance(r, list)

def test_normals(mod):
    r = asyncio.run(mod.get_climate_normals("2403201", 5))
    assert isinstance(r, list)

def test_ltce_stations(mod):
    r = asyncio.run(mod.search_ltce_stations(None, 3))
    assert isinstance(r, list) and len(r) == 3
