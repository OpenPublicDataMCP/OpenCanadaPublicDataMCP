import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_van", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def _has(d, keys):
    for k in keys: assert k in d, f"missing {k}"

def test_search(mod):
    r = asyncio.run(mod.search_van_datasets("transit", 3))
    assert isinstance(r, list) and r

def test_stats(mod):
    r = asyncio.run(mod.get_van_stats())
    _has(r, ["total_datasets"])
    assert r["total_datasets"] > 50

def test_recent(mod):
    r = asyncio.run(mod.list_recent_van_datasets(3))
    assert isinstance(r, list) and len(r) == 3

def test_get_and_query(mod):
    s = asyncio.run(mod.search_van_datasets("", 1))
    if s and s[0].get("id"):
        meta = asyncio.run(mod.get_van_dataset(s[0]["id"]))
        _has(meta, ["id", "title"])
        q = asyncio.run(mod.query_van_dataset(s[0]["id"], limit=2))
        assert isinstance(q, dict)
