import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_tt", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_transit_stats())
    assert r["subway_delays"] > 100
    assert r["streetcar_delays"] > 100
    assert r["bus_delays"] > 100
    assert r["ptc_trip_rows"] > 100

def test_subway(mod):
    r = asyncio.run(mod.get_recent_subway_delays(3))
    assert isinstance(r, list) and len(r) == 3

def test_streetcar(mod):
    r = asyncio.run(mod.get_recent_streetcar_delays(3))
    assert isinstance(r, list) and len(r) == 3

def test_bus(mod):
    r = asyncio.run(mod.get_recent_bus_delays(3))
    assert isinstance(r, list) and len(r) == 3

def test_ptc(mod):
    r = asyncio.run(mod.get_ptc_recent(3))
    assert isinstance(r, list) and len(r) == 3
