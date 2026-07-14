import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_jb", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_jobbank_stats())
    assert r["wages_rows_2025"] > 10000

def test_lookup(mod):
    r = asyncio.run(mod.lookup_noc_codes("nurse", 5))
    assert isinstance(r, list) and len(r) >= 1

def test_wages_for_occupation(mod):
    r = asyncio.run(mod.get_wages_for_occupation("00010", None, 5))
    assert isinstance(r, list) and len(r) >= 1
    assert r[0]["occupation"] == "Legislators"

def test_wages_by_province(mod):
    r = asyncio.run(mod.get_wages_by_province("BC", 5))
    assert isinstance(r, list) and len(r) >= 1
    assert all(row["province"] == "BC" for row in r)
