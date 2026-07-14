import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_npri", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_npri_stats())
    assert r["total_facilities"] > 1000

def test_by_province(mod):
    r = asyncio.run(mod.get_facilities_by_province("AB", 5))
    assert isinstance(r, list) and len(r) == 5
    assert all(f["province"] == "AB" for f in r)

def test_by_sector(mod):
    r = asyncio.run(mod.get_facilities_by_sector("Oil and Gas", 5))
    assert isinstance(r, list) and len(r) == 5

def test_by_city(mod):
    r = asyncio.run(mod.get_facilities_by_city("Toronto", 3))
    assert isinstance(r, list)

def test_search(mod):
    r = asyncio.run(mod.search_facilities_by_company("Enbridge", 5))
    assert isinstance(r, list)

def test_count(mod):
    r = asyncio.run(mod.count_facilities("ProvinceCode = 'QC'"))
    assert r["count"] > 100
