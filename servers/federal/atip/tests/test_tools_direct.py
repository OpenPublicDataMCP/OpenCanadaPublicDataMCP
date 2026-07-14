import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_atip", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_atip_stats())
    assert r["total_summaries"] > 100000

def test_recent(mod):
    r = asyncio.run(mod.get_recent_atip_summaries(3))
    assert isinstance(r, list) and len(r) == 3

def test_by_year(mod):
    r = asyncio.run(mod.get_atip_by_year(2024, None, 3))
    assert isinstance(r, list)
    assert all(row["year"] == "2024" or row["year"] == 2024 for row in r)

def test_by_dept(mod):
    r = asyncio.run(mod.get_atip_by_department("Department of National Defence", 3))
    assert isinstance(r, list)
