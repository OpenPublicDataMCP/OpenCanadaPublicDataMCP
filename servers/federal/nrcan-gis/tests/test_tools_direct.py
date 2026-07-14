import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_nrcan", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_nrcan_stats())
    assert r["total_services"] > 100

def test_search(mod):
    r = asyncio.run(mod.search_nrcan_services("critical", True, 5))
    assert isinstance(r, list) and len(r) >= 1
    assert all("_en" in s["name"] for s in r)

def test_describe(mod):
    r = asyncio.run(mod.describe_nrcan_service("critical_minerals_en"))
    assert r["name"] == "critical_minerals_en"
    assert isinstance(r["layers"], list) and len(r["layers"]) >= 3

def test_fields(mod):
    r = asyncio.run(mod.get_nrcan_layer_fields("critical_minerals_en", 0))
    assert isinstance(r, list) and len(r) >= 3

def test_query(mod):
    r = asyncio.run(mod.query_nrcan_layer("critical_minerals_en", 0, "1=1", "*", 3))
    assert r["num_returned"] == 3

def test_count(mod):
    r = asyncio.run(mod.count_nrcan_features("critical_minerals_en", 0))
    assert r["count"] > 0
