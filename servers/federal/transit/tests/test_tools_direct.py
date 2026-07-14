import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_t", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_cities(mod):
    r = asyncio.run(mod.list_transit_cities())
    assert "toronto" in r and "vancouver" in r and "calgary" in r

def test_routes_ttc(mod):
    r = asyncio.run(mod.list_routes("toronto"))
    assert isinstance(r, list) and len(r) > 20

def test_route_stops(mod):
    r = asyncio.run(mod.get_route_stops("toronto", "501"))
    assert isinstance(r, dict)

def test_predictions(mod):
    r = asyncio.run(mod.get_predictions_for_stop("toronto", "5203"))
    assert isinstance(r, list)

def test_vehicles(mod):
    r = asyncio.run(mod.get_all_vehicles("toronto", "501"))
    assert isinstance(r, list)
