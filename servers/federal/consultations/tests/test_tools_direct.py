import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_con", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_consultations_stats())
    assert r["total_consultations"] > 500

def test_search(mod):
    r = asyncio.run(mod.search_consultations("climate", False, 5))
    assert isinstance(r, list) and len(r) >= 1

def test_open(mod):
    r = asyncio.run(mod.get_open_consultations(None, 5))
    assert isinstance(r, list) and len(r) >= 1
    assert all("open" in (x.get("status") or "").lower() for x in r)

def test_by_org(mod):
    r = asyncio.run(mod.get_consultations_by_organization("Health Canada", 5))
    assert isinstance(r, list) and len(r) >= 1

def test_subjects(mod):
    r = asyncio.run(mod.list_subjects())
    assert isinstance(r, list) and len(r) >= 5
