import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_corp", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_corporations_stats())
    assert r["auth"] == "none"

def test_search(mod):
    r = asyncio.run(mod.search_corporations_by_name("canada", 5))
    assert isinstance(r, list) and len(r) >= 1
    assert all("corp_number" in c for c in r)

def test_lookup(mod):
    s = asyncio.run(mod.search_corporations_by_name("canada", 1))
    if s:
        r = asyncio.run(mod.get_corporation(s[0]["corp_number"]))
        assert r["corp_number"] == s[0]["corp_number"]

def test_directors(mod):
    s = asyncio.run(mod.search_corporations_by_name("canada", 1))
    if s:
        r = asyncio.run(mod.get_corporation_directors(s[0]["corp_number"]))
        assert isinstance(r, list) or isinstance(r, dict)

def test_documents(mod):
    s = asyncio.run(mod.search_corporations_by_name("canada", 1))
    if s:
        r = asyncio.run(mod.get_corporation_documents(s[0]["corp_number"], 5))
        assert isinstance(r, list) or isinstance(r, dict)
