import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_hq", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_hq_stats())
    assert r["total_datasets"] >= 20

def test_search(mod):
    r = asyncio.run(mod.search_hq_datasets("pannes", 5))
    assert isinstance(r, list)

def test_get_dataset(mod):
    r = asyncio.run(mod.get_hq_dataset("pannes-interruptions"))
    assert r["id"] == "pannes-interruptions"
    assert isinstance(r["fields"], list)

def test_outages(mod):
    r = asyncio.run(mod.get_current_outages(5))
    assert "total_active_outages" in r
    assert isinstance(r["outages"], list)

def test_query(mod):
    r = asyncio.run(mod.query_hq_dataset("pannes-interruptions", limit=1))
    assert isinstance(r, dict)
