import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_aqhi", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_aqhi_stats())
    assert r["stations"] > 50

def test_provinces(mod):
    r = asyncio.run(mod.list_aqhi_provinces())
    assert isinstance(r, list) and len(r) >= 4

def test_search(mod):
    r = asyncio.run(mod.search_aqhi_stations("Toronto", None, 5))
    assert isinstance(r, list)

def test_current(mod):
    stns = asyncio.run(mod.search_aqhi_stations(None, "ont", 1))
    if stns and stns[0].get("location_id"):
        r = asyncio.run(mod.get_current_aqhi(stns[0]["location_id"]))
        assert "location_id" in r or "error" in r

def test_forecast(mod):
    stns = asyncio.run(mod.search_aqhi_stations(None, "qc", 1))
    if stns and stns[0].get("location_id"):
        r = asyncio.run(mod.get_aqhi_forecast(stns[0]["location_id"]))
        assert isinstance(r, list)
