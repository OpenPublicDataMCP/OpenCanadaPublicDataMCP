import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_c", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_list_dataflows(mod):
    r = asyncio.run(mod.list_dataflows(limit=5))
    assert isinstance(r, list) and r

def test_list_dataflows_filtered(mod):
    r = asyncio.run(mod.list_dataflows(query="population", limit=5))
    assert isinstance(r, list)
