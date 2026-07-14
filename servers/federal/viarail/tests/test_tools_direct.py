import asyncio, importlib.util
from pathlib import Path
import pytest
MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_via", MAIN_PY)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def test_stats(mod):
    r = asyncio.run(mod.get_viarail_stats())
    assert r["active_trains"] > 0

def test_active(mod):
    r = asyncio.run(mod.list_active_trains(5))
    assert isinstance(r, list) and len(r) >= 1
    assert all("train" in x for x in r)

def test_detail(mod):
    s = asyncio.run(mod.list_active_trains(1))
    if s:
        r = asyncio.run(mod.get_train_detail(s[0]["train"]))
        assert r["train"] == s[0]["train"]
        assert isinstance(r["stops"], list)

def test_delayed(mod):
    r = asyncio.run(mod.get_delayed_trains(5, 10))
    assert isinstance(r, list)

def test_between(mod):
    r = asyncio.run(mod.get_trains_between("Toronto", "Ottawa", 5))
    assert isinstance(r, list)
