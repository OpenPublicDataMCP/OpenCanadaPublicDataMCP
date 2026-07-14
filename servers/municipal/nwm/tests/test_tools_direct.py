import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_nwm", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def _has(d, keys):
    for k in keys: assert k in d, f"missing {k}"

def test_search(mod):
    r = asyncio.run(mod.search_nwm_datasets("transit", 3))
    assert isinstance(r, list)

def test_stats(mod):
    r = asyncio.run(mod.get_nwm_stats())
    _has(r, ["total_datasets"])
    assert r["total_datasets"] > 10

def test_themes(mod):
    r = asyncio.run(mod.list_nwm_themes())
    assert isinstance(r, list) and r

def test_recent(mod):
    r = asyncio.run(mod.list_recent_nwm_datasets(3))
    assert isinstance(r, list) and len(r) == 3

def test_get(mod):
    s = asyncio.run(mod.search_nwm_datasets("", 1))
    if s:
        r = asyncio.run(mod.get_nwm_dataset(s[0]["id"]))
        _has(r, ["id", "title"])
