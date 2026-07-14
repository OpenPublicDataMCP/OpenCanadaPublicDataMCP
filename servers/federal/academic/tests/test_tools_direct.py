import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_ac", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_academic_stats())
    assert r["canadian_works"] > 1000000

def test_search(mod):
    r = asyncio.run(mod.search_canadian_papers("climate change", 2020, 2024, False, 5))
    assert isinstance(r, list) and len(r) == 5
    assert all(x.get("title") for x in r)

def test_top_cited(mod):
    r = asyncio.run(mod.get_top_cited_papers("machine learning", 2020, 3))
    assert isinstance(r, list) and len(r) == 3

def test_institutions(mod):
    r = asyncio.run(mod.search_canadian_institutions("Toronto", 3))
    assert isinstance(r, list) and len(r) >= 1

def test_crossref(mod):
    r = asyncio.run(mod.search_crossref_canadian("wildfire", 2020, 3))
    assert isinstance(r, list) and len(r) >= 1
