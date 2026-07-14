import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_on511", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_511_stats())
    assert r["active_events"] > 0
    assert r["cameras"] > 0

def test_events_401(mod):
    r = asyncio.run(mod.get_road_events("401", 5))
    assert isinstance(r, list)

def test_conditions(mod):
    r = asyncio.run(mod.get_road_conditions(None, 3))
    assert isinstance(r, list) and len(r) <= 3

def test_cameras(mod):
    r = asyncio.run(mod.get_traffic_cameras(None, 3))
    assert isinstance(r, list) and len(r) == 3

