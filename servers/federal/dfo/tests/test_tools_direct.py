import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_dfo", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_dfo_stats())
    assert isinstance(r, dict) and r["total_services"] > 500

def test_search(mod):
    r = asyncio.run(mod.search_dfo_services("fish", 5))
    assert isinstance(r, list) and r

def test_describe(mod):
    r = asyncio.run(mod.describe_dfo_service("fish_biodiversity_database"))
    assert isinstance(r, dict) and "layers" in r

def test_fields(mod):
    r = asyncio.run(mod.get_layer_fields("fish_biodiversity_database", 0))
    assert isinstance(r, list) and r

def test_count(mod):
    r = asyncio.run(mod.count_dfo_features("fish_biodiversity_database", 0))
    assert isinstance(r, dict) and r["count"] > 0
