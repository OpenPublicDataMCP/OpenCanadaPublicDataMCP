import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_fuel", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_fuel_stats())
    assert r["canadian_rows"] > 100
    assert r["international_rows"] > 100

def test_canadian(mod):
    r = asyncio.run(mod.get_canadian_gasoline_prices("Total", 5))
    assert isinstance(r, list) and len(r) == 5
    assert "Toronto" in r[0] or "Ottawa" in r[0]

def test_history(mod):
    r = asyncio.run(mod.get_gasoline_price_history("Toronto", 10))
    assert isinstance(r, list) and len(r) >= 5
    assert all(row.get("city") == "Toronto" for row in r)

def test_international(mod):
    r = asyncio.run(mod.get_international_gasoline_prices("Total", 3))
    assert isinstance(r, list) and len(r) == 3

def test_composition(mod):
    r = asyncio.run(mod.get_pump_price_composition(5))
    assert isinstance(r, list)

def test_cities(mod):
    r = asyncio.run(mod.list_canadian_cities())
    assert "Toronto" in r
