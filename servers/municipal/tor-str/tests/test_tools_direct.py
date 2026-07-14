import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_str", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_str_stats())
    assert r["total_registrations"] > 1000

def test_search(mod):
    r = asyncio.run(mod.search_str("M5V", 3))
    assert isinstance(r, list)

def test_by_ward(mod):
    r = asyncio.run(mod.get_str_by_ward("Parkdale-High Park", 3))
    assert isinstance(r, list) and len(r) >= 1

def test_by_postal(mod):
    r = asyncio.run(mod.get_str_by_postal("M5V", 3))
    assert isinstance(r, list) and len(r) >= 1
