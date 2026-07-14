import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_sun", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_sunshine_stats("2020"))
    assert r["total_records"] > 100000

def test_search_name(mod):
    r = asyncio.run(mod.search_by_name("Aarts", "2020", 5))
    assert isinstance(r, list) and len(r) >= 1

def test_search_employer(mod):
    r = asyncio.run(mod.search_by_employer("Toronto", "2020", 5))
    assert isinstance(r, list) and len(r) >= 1

def test_by_sector(mod):
    r = asyncio.run(mod.get_by_sector("Colleges", "2020", 5))
    assert isinstance(r, list) and len(r) >= 1

def test_years(mod):
    r = asyncio.run(mod.list_years())
    assert isinstance(r, list) and len(r) >= 10
