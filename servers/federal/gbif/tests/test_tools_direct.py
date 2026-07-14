import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_gbif", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_gbif_stats())
    assert r["canada_occurrences"] > 1000000

def test_search_species(mod):
    r = asyncio.run(mod.search_species_in_canada("polar bear", 3))
    assert isinstance(r, list) and len(r) <= 3

def test_by_province(mod):
    r = asyncio.run(mod.get_occurrences_by_province("Quebec", None, 3))
    assert isinstance(r, list) and len(r) == 3

def test_lookup(mod):
    r = asyncio.run(mod.lookup_species("Ursus maritimus", 2))
    assert isinstance(r, list) and len(r) >= 1

def test_count(mod):
    r = asyncio.run(mod.count_occurrences(None, "Animalia", None))
    assert r["count"] > 100000
