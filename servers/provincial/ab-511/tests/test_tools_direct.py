import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_ab511", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_511_stats())
    assert r["active_events"] > 0 or r["cameras"] > 0

def test_events(mod):
    r = asyncio.run(mod.get_road_events(None, 5))
    assert isinstance(r, list)

def test_cameras(mod):
    r = asyncio.run(mod.get_traffic_cameras(None, 3))
    assert isinstance(r, list)
