import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_em", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_emergency_stats())
    assert r["neighbourhoods_tracked"] > 100
    assert r["hate_crime_records"] > 500
    assert r["fire_incident_records"] > 100000

def test_neighbourhoods(mod):
    r = asyncio.run(mod.list_neighbourhoods(10))
    assert isinstance(r, list) and len(r) == 10

def test_crime_by_hood(mod):
    r = asyncio.run(mod.get_crime_rates_by_neighbourhood("Downtown", 3))
    assert isinstance(r, list)

def test_recent_hate(mod):
    r = asyncio.run(mod.get_recent_hate_crimes(3))
    assert isinstance(r, list) and len(r) == 3

def test_hate_by_year(mod):
    r = asyncio.run(mod.get_hate_crimes_by_year(2024, 3))
    assert isinstance(r, list)

def test_recent_fire(mod):
    r = asyncio.run(mod.get_recent_fire_incidents(3))
    assert isinstance(r, list) and len(r) == 3

def test_search_fire(mod):
    r = asyncio.run(mod.search_fire_incidents("smoke", 3))
    assert isinstance(r, list)
