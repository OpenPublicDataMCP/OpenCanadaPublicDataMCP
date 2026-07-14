import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_wf", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_wildfire_stats())
    assert r["total_fires_this_season"] > 0

def test_active(mod):
    r = asyncio.run(mod.get_active_wildfires(5))
    assert isinstance(r, list)

def test_of_note(mod):
    r = asyncio.run(mod.get_wildfires_of_note(5))
    assert isinstance(r, list)

def test_largest(mod):
    r = asyncio.run(mod.get_largest_wildfires(5))
    assert isinstance(r, list)

def test_search(mod):
    r = asyncio.run(mod.search_wildfires("kinuseo", 3))
    assert isinstance(r, list)
