import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_bwt", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_border_stats())
    assert r["ports_of_entry"] > 20

def test_list_bc(mod):
    r = asyncio.run(mod.list_ports_of_entry("BC", 20))
    assert isinstance(r, list) and len(r) >= 1

def test_by_name(mod):
    r = asyncio.run(mod.get_port_wait("Peace"))
    assert isinstance(r, list)

def test_busiest(mod):
    r = asyncio.run(mod.get_busiest_ports(5, "traveller"))
    assert isinstance(r, list)
