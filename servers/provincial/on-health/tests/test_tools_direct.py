import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_hl", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_on_health_stats())
    assert r["hospital_icu_rows"] > 1000

def test_hospitalizations(mod):
    r = asyncio.run(mod.get_recent_covid_hospitalizations(3))
    assert isinstance(r, list) and len(r) == 3

def test_icu_capacity(mod):
    r = asyncio.run(mod.get_icu_bed_capacity(3))
    assert isinstance(r, list) and len(r) == 3

def test_vaccines(mod):
    r = asyncio.run(mod.get_vaccine_totals(3))
    assert isinstance(r, list)

def test_rabies(mod):
    r = asyncio.run(mod.get_rabies_cases(3))
    assert isinstance(r, list) and len(r) >= 1

def test_positivity(mod):
    r = asyncio.run(mod.get_covid_positivity_by_age(3))
    assert isinstance(r, list)
