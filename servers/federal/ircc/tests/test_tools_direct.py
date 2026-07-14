import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_ircc", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_list_types(mod):
    r = asyncio.run(mod.list_application_types())
    assert isinstance(r, list) and r

def test_get_times(mod):
    types = asyncio.run(mod.list_application_types())
    r = asyncio.run(mod.get_processing_times(types[0]))
    assert isinstance(r, dict)

def test_countries(mod):
    r = asyncio.run(mod.list_countries())
    assert isinstance(r, list)
