import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_miss", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def _has(d, keys):
    for k in keys: assert k in d, f"missing {k}"

def test_search(mod):
    r = asyncio.run(mod.search_miss_datasets("transit", 3))
    assert isinstance(r, list)

def test_stats(mod):
    r = asyncio.run(mod.get_miss_stats())
    _has(r, ["total_datasets"])
    assert r["total_datasets"] > 50

def test_themes(mod):
    r = asyncio.run(mod.list_miss_themes())
    assert isinstance(r, list) and r

def test_recent(mod):
    r = asyncio.run(mod.list_recent_miss_datasets(3))
    assert isinstance(r, list) and len(r) == 3

def test_get(mod):
    s = asyncio.run(mod.search_miss_datasets("", 1))
    if s:
        r = asyncio.run(mod.get_miss_dataset(s[0]["id"]))
        _has(r, ["id", "title"])
