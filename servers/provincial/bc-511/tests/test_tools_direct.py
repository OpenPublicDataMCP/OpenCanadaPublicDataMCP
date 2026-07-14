import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_bc511", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_bc511_stats())
    assert r["active_events"] > 0

def test_events(mod):
    r = asyncio.run(mod.get_road_events(None, None, 5))
    assert isinstance(r, list) and len(r) >= 1

def test_closures(mod):
    r = asyncio.run(mod.get_closures(5))
    assert isinstance(r, list)

def test_cameras(mod):
    r = asyncio.run(mod.get_highway_cameras(None, 5))
    assert isinstance(r, list) and len(r) == 5
