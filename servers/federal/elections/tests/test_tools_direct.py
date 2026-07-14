import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_elec", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_elections_stats())
    assert r["elections"][2021]["ridings"] == 338
    assert r["elections"][2019]["ridings"] == 338

def test_riding_2021(mod):
    r = asyncio.run(mod.get_riding_result("Toronto Centre", 2021, 3))
    assert isinstance(r, list) and len(r) >= 1

def test_riding_2019(mod):
    r = asyncio.run(mod.get_riding_result("Toronto Centre", 2019, 3))
    assert isinstance(r, list) and len(r) >= 1

def test_by_province(mod):
    r = asyncio.run(mod.get_ridings_by_province("Yukon", 2021, 3))
    assert isinstance(r, list) and len(r) >= 1

def test_lowest_turnout(mod):
    r = asyncio.run(mod.get_lowest_turnout_ridings(2021, 5))
    assert isinstance(r, list) and len(r) == 5

def test_candidates(mod):
    r = asyncio.run(mod.get_candidates_in_riding("Toronto Centre", 2021, 5))
    assert isinstance(r, list) and len(r) >= 1

def test_party_totals(mod):
    r = asyncio.run(mod.get_party_totals(2021, 20))
    assert isinstance(r, list) and len(r) >= 5
