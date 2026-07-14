import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_han", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_hansard_stats())
    assert "portal" in r

def test_recent_debates(mod):
    r = asyncio.run(mod.list_recent_debates(5))
    assert isinstance(r, list) and len(r) == 5

def test_search_speeches(mod):
    r = asyncio.run(mod.search_hansard_speeches("climate", None, 5))
    assert isinstance(r, list) and len(r) >= 1

def test_bills(mod):
    r = asyncio.run(mod.search_bills(None, "45-1", 5))
    assert isinstance(r, list)

def test_politicians(mod):
    r = asyncio.run(mod.search_politicians(None, 5))
    assert isinstance(r, list) and len(r) == 5

def test_committees(mod):
    r = asyncio.run(mod.list_committees(5))
    assert isinstance(r, list) and len(r) == 5

def test_votes(mod):
    r = asyncio.run(mod.get_recent_votes(5))
    assert isinstance(r, list) and len(r) == 5
