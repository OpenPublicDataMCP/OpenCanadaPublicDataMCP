import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_rep", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_postal(mod):
    r = asyncio.run(mod.get_representatives_by_postal_code("K1A0A9"))  # PMO
    assert isinstance(r, dict) and r.get("representatives")

def test_search(mod):
    r = asyncio.run(mod.search_representatives(name="Trudeau", limit=5))
    assert isinstance(r, list)

def test_sets(mod):
    r = asyncio.run(mod.list_representative_sets(5))
    assert isinstance(r, list) and r

def test_boundaries(mod):
    r = asyncio.run(mod.list_boundary_sets(5))
    assert isinstance(r, list) and r
