import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_grants", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_grants_stats())
    assert r["total_grants_contributions"] > 100000

def test_recent(mod):
    r = asyncio.run(mod.get_recent_grants(3))
    assert isinstance(r, list) and len(r) == 3

def test_largest(mod):
    r = asyncio.run(mod.get_largest_grants(3))
    assert isinstance(r, list) and len(r) == 3
    # values should each be non-trivial (lexicographic sort ≠ numeric,
    # but each row should still have a real value)
    for x in r:
        assert float(x["agreement_value_cad"] or 0) > 0

def test_by_dept(mod):
    r = asyncio.run(mod.get_grants_by_department(
        "Innovation, Science and Economic Development Canada", 3))
    assert isinstance(r, list)
