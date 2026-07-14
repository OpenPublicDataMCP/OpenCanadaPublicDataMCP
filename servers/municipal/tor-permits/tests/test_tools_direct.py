import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_perm", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_permits_stats())
    assert r["active_building_permits"] > 10000

def test_recent(mod):
    r = asyncio.run(mod.get_recent_permits(3))
    assert isinstance(r, list) and len(r) == 3

def test_by_postal(mod):
    r = asyncio.run(mod.get_permits_by_postal("M5V", 3))
    assert isinstance(r, list)

def test_search(mod):
    r = asyncio.run(mod.search_permits("residential", 3))
    assert isinstance(r, list)

def test_dev_apps(mod):
    r = asyncio.run(mod.search_dev_applications("rezoning", 3))
    assert isinstance(r, list)
