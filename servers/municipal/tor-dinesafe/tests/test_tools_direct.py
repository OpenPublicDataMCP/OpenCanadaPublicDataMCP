import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_ds", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_dinesafe_stats())
    assert r["total_records"] > 50000

def test_recent(mod):
    r = asyncio.run(mod.get_recent_inspections(3))
    assert isinstance(r, list) and len(r) == 3

def test_search(mod):
    r = asyncio.run(mod.search_establishments("Tim Hortons", 3))
    assert isinstance(r, list)

def test_critical(mod):
    r = asyncio.run(mod.get_inspections_with_critical_violations(3))
    assert isinstance(r, list)

def test_status(mod):
    r = asyncio.run(mod.get_inspections_by_status("Pass", 3))
    assert isinstance(r, list)
