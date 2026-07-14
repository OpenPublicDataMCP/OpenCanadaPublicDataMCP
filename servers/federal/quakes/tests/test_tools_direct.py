import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_quakes", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def _has(d, keys):
    for k in keys: assert k in d, f"missing {k}"

def test_list_canadian(mod):
    r = asyncio.run(mod.list_canadian_earthquakes(period="month", min_magnitude=1.0, limit=5))
    assert isinstance(r, list)  # may be empty on quiet days
    if r:
        _has(r[0], ["magnitude", "place", "lat", "lon"])

def test_stats(mod):
    r = asyncio.run(mod.get_earthquake_stats(period="week"))
    _has(r, ["global_count", "canada_count", "canada_by_magnitude"])

def test_significant(mod):
    r = asyncio.run(mod.list_significant_earthquakes(period="month", limit=5))
    assert isinstance(r, list)

def test_near(mod):
    # Vancouver area, radius 500 km, last month
    r = asyncio.run(mod.earthquakes_near(49.28, -123.12, 500, period="month"))
    assert isinstance(r, list)
