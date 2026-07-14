import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_saf", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_safety_stats())
    assert r["bike_thefts"] > 10000
    assert r["traffic_collisions"] > 100000
    assert r["beach_water_samples"] > 1000

def test_recent_thefts(mod):
    r = asyncio.run(mod.get_recent_bike_thefts(3))
    assert isinstance(r, list) and len(r) == 3

def test_thefts_by_year(mod):
    r = asyncio.run(mod.get_bike_thefts_by_year(2024, 3))
    assert isinstance(r, list)

def test_recent_collisions(mod):
    r = asyncio.run(mod.get_recent_collisions(3))
    assert isinstance(r, list) and len(r) == 3

def test_fatal_collisions(mod):
    r = asyncio.run(mod.get_fatal_collisions(3))
    assert isinstance(r, list)

def test_recent_beach(mod):
    r = asyncio.run(mod.get_recent_beach_samples(3))
    assert isinstance(r, list) and len(r) == 3
