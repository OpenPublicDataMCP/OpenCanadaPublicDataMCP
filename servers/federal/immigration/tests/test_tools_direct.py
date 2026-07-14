import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_imm", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_immigration_stats())
    assert r["asylum_records"] > 100

def test_by_province(mod):
    r = asyncio.run(mod.get_asylum_claims_by_province("Ontario", 5))
    assert isinstance(r, list) and len(r) == 5

def test_by_year(mod):
    r = asyncio.run(mod.get_asylum_claims_by_year(2024, 5))
    assert isinstance(r, list) and len(r) == 5

def test_recent(mod):
    r = asyncio.run(mod.get_recent_asylum_claims(3))
    assert isinstance(r, list) and len(r) == 3
