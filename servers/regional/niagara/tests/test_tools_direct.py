"""Live tests for niagara-opendata."""
import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_niagara", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def _has(d, keys):
    assert isinstance(d, dict)
    for k in keys: assert k in d, f"missing {k}"

def test_search(mod):
    r = asyncio.run(mod.search_datasets("data", 3))
    assert isinstance(r, list) and r

def test_get_stats(mod):
    r = asyncio.run(mod.get_stats())
    _has(r, ["total_datasets", "total_organizations"])
    assert r["total_datasets"] and r["total_datasets"] > 100

def test_list_top_publishers(mod):
    r = asyncio.run(mod.list_top_publishers(5))
    assert isinstance(r, list) and r

def test_list_organizations(mod):
    r = asyncio.run(mod.list_organizations(limit=5))
    assert isinstance(r, list)

def test_list_recent(mod):
    r = asyncio.run(mod.list_recent_datasets(3))
    assert isinstance(r, list) and len(r) == 3

def test_get_dataset_and_resources(mod):
    s = asyncio.run(mod.search_datasets("data", 1))
    if s:
        r = asyncio.run(mod.get_dataset(s[0]["name"]))
        _has(r, ["id", "name", "title"])
        res = asyncio.run(mod.get_dataset_resources(s[0]["name"]))
        assert isinstance(res, list)
