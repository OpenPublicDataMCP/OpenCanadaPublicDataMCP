import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_ctr", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_contract_stats())
    assert r["total_contracts"] > 100000

def test_recent(mod):
    r = asyncio.run(mod.get_recent_contracts(3))
    assert isinstance(r, list) and len(r) == 3

def test_largest(mod):
    r = asyncio.run(mod.get_largest_contracts(3))
    assert isinstance(r, list) and len(r) == 3
    vals = [float(x["contract_value_cad"] or 0) for x in r]
    assert vals == sorted(vals, reverse=True)

def test_by_dept(mod):
    r = asyncio.run(mod.get_contracts_by_department("Department of National Defence", 3))
    assert isinstance(r, list)
