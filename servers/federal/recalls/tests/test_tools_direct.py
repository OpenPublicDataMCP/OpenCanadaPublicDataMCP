import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_rec", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_recalls_stats())
    assert r["total_records"] > 20000

def test_orgs(mod):
    r = asyncio.run(mod.list_organizations())
    assert any(o["organization"] == "CFIA" for o in r)

def test_search(mod):
    r = asyncio.run(mod.search_recalls("milk", "CFIA", False, 5))
    assert isinstance(r, list)
    assert all(x["organization"] == "CFIA" for x in r)

def test_recent(mod):
    r = asyncio.run(mod.get_recent_recalls(365, None, 5))
    assert isinstance(r, list) and len(r) >= 1

def test_by_id(mod):
    recent = asyncio.run(mod.get_recent_recalls(365, None, 1))
    if recent:
        r = asyncio.run(mod.get_recall_by_id(recent[0]["id"]))
        assert r["id"] == recent[0]["id"]
