import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_aeso", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_aeso_stats())
    assert r["csd_row_count"] > 100
    assert r["last_update"]

def test_summary(mod):
    r = asyncio.run(mod.get_grid_summary())
    assert r["as_of"]
    assert r["megawatts"].get("Alberta Total Net Generation", 0) > 3000

def test_fuel_mix(mod):
    r = asyncio.run(mod.get_generation_by_fuel())
    assert isinstance(r, list) and len(r) >= 5
    assert all("fuel" in row for row in r)

def test_interchange(mod):
    r = asyncio.run(mod.get_interchange())
    assert isinstance(r, list) and len(r) == 3
    assert {row["neighbour"] for row in r} == {"British Columbia", "Montana", "Saskatchewan"}

def test_assets(mod):
    r = asyncio.run(mod.list_generation_assets("wind", 5))
    assert isinstance(r, list)
