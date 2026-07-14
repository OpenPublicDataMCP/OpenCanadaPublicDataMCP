import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_legal", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_legal_stats())
    assert r["total_documents"] > 100000

def test_datasets(mod):
    r = asyncio.run(mod.list_datasets())
    assert isinstance(r, list) and len(r) >= 5

def test_search(mod):
    r = asyncio.run(mod.search_legal("climate", None, None, None, None, "en", "default", 3))
    assert isinstance(r, list) and len(r) == 3
    assert all(x.get("citation_en") for x in r)

def test_search_dataset(mod):
    r = asyncio.run(mod.search_legal("charter", "SCC", None, None, None, "en", "newest_first", 2))
    assert isinstance(r, list)

def test_fetch(mod):
    s = asyncio.run(mod.search_legal("climate", None, None, None, None, "en", "default", 1))
    if s and s[0].get("citation_en"):
        r = asyncio.run(mod.get_full_text(s[0]["citation_en"], "en"))
        assert "text" in r
