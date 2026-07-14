import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_parl", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def _has(d, keys):
    for k in keys: assert k in d, f"missing {k}"

def test_search_mps(mod):
    r = asyncio.run(mod.search_mps(party="Liberal", limit=3))
    assert isinstance(r, list) and r
    _has(r[0], ["first_name", "party", "province"])

def test_get_mp(mod):
    s = asyncio.run(mod.search_mps(limit=1))
    r = asyncio.run(mod.get_mp(s[0]["person_id"]))
    _has(r, ["first_name", "last_name"])

def test_count_by_party(mod):
    r = asyncio.run(mod.count_mps_by_party())
    assert isinstance(r, dict) and r
    assert sum(r.values()) > 200

def test_count_by_province(mod):
    r = asyncio.run(mod.count_mps_by_province())
    assert "Ontario" in r or "Quebec" in r

def test_search_bills(mod):
    r = asyncio.run(mod.search_bills(parliament=44, limit=3))
    assert isinstance(r, list) and r
    _has(r[0], ["number", "title_en", "status"])

def test_get_bill(mod):
    s = asyncio.run(mod.search_bills(parliament=44, limit=1))
    r = asyncio.run(mod.get_bill(s[0]["number"], parliament=44))
    _has(r, ["number", "title_en"])

def test_list_recent_bills(mod):
    r = asyncio.run(mod.list_recent_bills(parliament=44, limit=3))
    assert isinstance(r, list) and r

def test_get_parl_stats(mod):
    r = asyncio.run(mod.get_parl_stats(parliament=44))
    _has(r, ["parliament", "total_bills_this_parliament", "current_mps"])
