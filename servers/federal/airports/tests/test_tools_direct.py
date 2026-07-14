import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_air", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_metar_yyz(mod):
    r = asyncio.run(mod.get_metar("CYYZ"))
    assert isinstance(r, list) and r
    assert r[0]["airport"] == "CYYZ"

def test_metar_multi(mod):
    r = asyncio.run(mod.get_metar("CYYZ,CYVR,CYUL"))
    assert isinstance(r, list) and len(r) >= 2

def test_taf(mod):
    r = asyncio.run(mod.get_taf("CYYZ"))
    assert isinstance(r, list) and r

def test_canadian_metars(mod):
    r = asyncio.run(mod.get_canadian_metars())
    assert isinstance(r, list) and len(r) >= 10
