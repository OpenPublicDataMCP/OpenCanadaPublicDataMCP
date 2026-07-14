import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_dpd", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def _has(d, keys):
    for k in keys: assert k in d, f"missing {k}"

def test_search_by_brand(mod):
    r = asyncio.run(mod.search_drug_by_brand("aspirin", 3))
    assert isinstance(r, list) and r
    _has(r[0], ["din", "brand_name"])

def test_search_by_ai(mod):
    r = asyncio.run(mod.search_drug_by_active_ingredient("ibuprofen", 3))
    assert isinstance(r, list) and r

def test_get_by_din(mod):
    s = asyncio.run(mod.search_drug_by_brand("aspirin", 1))
    r = asyncio.run(mod.get_drug_by_din(s[0]["din"]))
    _has(r, ["din", "brand_name"])
