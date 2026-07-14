import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_geo", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_geonames_stats())
    assert "portal_locate" in r

def test_locate(mod):
    r = asyncio.run(mod.locate("Montreal", 5))
    assert isinstance(r, list) and len(r) >= 1
    assert any(x.get("lat") for x in r)

def test_search(mod):
    r = asyncio.run(mod.search_geonames("ontario", 5))
    assert isinstance(r, list) and len(r) >= 1
    assert all("id" in x for x in r)

def test_detail(mod):
    s = asyncio.run(mod.search_geonames("toronto", 1))
    if s:
        r = asyncio.run(mod.get_geoname_detail(s[0]["id"]))
        assert r["id"] == s[0]["id"]

def test_nearest(mod):
    r = asyncio.run(mod.find_nearest_geoname(43.65, -79.38, 20, 5))
    assert isinstance(r, list)
