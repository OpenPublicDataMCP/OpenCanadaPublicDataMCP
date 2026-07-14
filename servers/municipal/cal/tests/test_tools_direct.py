"""Live tests for ns-opendata."""
import asyncio, importlib.util
from pathlib import Path
import pytest

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("mod_cal", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _has(d, keys):
    assert isinstance(d, dict)
    for k in keys:
        assert k in d, f"missing {k}"


def test_search(mod):
    r = asyncio.run(mod.search_cal_datasets("health", 3))
    assert isinstance(r, list) and r


def test_get_stats(mod):
    r = asyncio.run(mod.get_cal_stats())
    _has(r, ["total_datasets", "total_categories"])
    assert r["total_datasets"] > 100


def test_list_categories(mod):
    r = asyncio.run(mod.list_cal_categories())
    assert isinstance(r, list) and r


def test_list_recent(mod):
    r = asyncio.run(mod.list_recent_cal_datasets(3))
    assert isinstance(r, list) and len(r) == 3


def test_list_by_category(mod):
    r = asyncio.run(mod.list_cal_datasets_by_category("Transportation/Transit", 3))
    assert isinstance(r, list) and r


def test_get_and_query(mod):
    s = asyncio.run(mod.search_cal_datasets("health", 1))
    assert s
    ds_id = s[0]["id"]
    meta = asyncio.run(mod.get_cal_dataset(ds_id))
    _has(meta, ["id", "name"])
    # SoQL query — some datasets are files (types other than dataset), skip if so
    if meta.get("id"):
        q = asyncio.run(mod.query_cal_dataset(ds_id, limit=2))
        assert isinstance(q, (list, dict))
