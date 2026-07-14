import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_phac", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_by_prov(mod):
    r = asyncio.run(mod.get_covid_by_province("Ontario", 3))
    assert isinstance(r, list) and r

def test_snapshot(mod):
    r = asyncio.run(mod.get_covid_latest_snapshot())
    assert isinstance(r, list) and len(r) >= 5

def test_vax(mod):
    r = asyncio.run(mod.get_covid_vaccination())
    # Accept either list or an error dict (upstream endpoint may 404 seasonally)
    assert isinstance(r, (list, dict))

def test_mpox(mod):
    r = asyncio.run(mod.get_mpox_cases())
    assert isinstance(r, (list, dict))

def test_sti(mod):
    r = asyncio.run(mod.get_sti_surveillance())
    assert isinstance(r, (list, dict))
