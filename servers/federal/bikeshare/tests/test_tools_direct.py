import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_bike", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_list_systems(mod):
    r = asyncio.run(mod.list_bike_share_systems())
    assert "toronto" in r and "montreal" in r

def test_status(mod):
    r = asyncio.run(mod.get_station_status("toronto", limit=5))
    assert isinstance(r, list) and len(r) == 5

def test_info(mod):
    r = asyncio.run(mod.get_station_info("toronto", limit=5))
    assert isinstance(r, list) and len(r) == 5

def test_with_bikes(mod):
    r = asyncio.run(mod.find_stations_with_bikes("toronto", min_bikes=1, limit=3))
    assert isinstance(r, list)

def test_near(mod):
    r = asyncio.run(mod.find_stations_near("toronto", 43.65, -79.38, 1.0))
    assert isinstance(r, list)
