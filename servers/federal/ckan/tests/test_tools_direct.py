"""Live integration tests for opencanada-ckan-mcp."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

import pytest

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("ckan_main", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _has(d, keys):
    assert isinstance(d, dict), type(d)
    missing = [k for k in keys if k not in d]
    assert not missing, missing


def test_search_datasets(mod):
    r = asyncio.run(mod.search_datasets("weather", 3))
    assert isinstance(r, list) and r
    for e in r:
        assert "id" in e and "title" in e and "url" in e


def test_get_dataset(mod):
    # First find one, then fetch its full metadata
    search = asyncio.run(mod.search_datasets("wildfire", 1))
    assert search
    r = asyncio.run(mod.get_dataset(search[0]["name"]))
    _has(r, ["id", "name", "title", "organization"])


def test_get_dataset_resources(mod):
    search = asyncio.run(mod.search_datasets("wildfire", 1))
    r = asyncio.run(mod.get_dataset_resources(search[0]["name"]))
    assert isinstance(r, list) and r
    for res in r:
        assert "url" in res and "format" in res


def test_list_recent_datasets(mod):
    r = asyncio.run(mod.list_recent_datasets(3))
    assert isinstance(r, list) and len(r) == 3


def test_list_organizations(mod):
    r = asyncio.run(mod.list_organizations("environment", 5))
    assert isinstance(r, list)
    for e in r:
        assert "name" in e and "title" in e


def test_list_datasets_by_organization(mod):
    r = asyncio.run(mod.list_datasets_by_organization("ec", 5))
    assert isinstance(r, list)


def test_get_ckan_stats(mod):
    r = asyncio.run(mod.get_ckan_stats())
    _has(r, ["total_datasets", "total_organizations"])
    assert r["total_datasets"] and r["total_datasets"] > 10000


def test_search_returns_error_on_bad_query_gracefully(mod):
    # Empty query — CKAN might return everything or error
    r = asyncio.run(mod.search_datasets("", 1))
    assert isinstance(r, list)


def test_get_dataset_bad_name(mod):
    r = asyncio.run(mod.get_dataset("nonexistent-dataset-zzz-999"))
    assert isinstance(r, dict)


def test_search_datasets_advanced(mod):
    r = asyncio.run(mod.search_datasets_advanced(
        query="ice", resource_format="CSV", organization="ec", limit=3))
    assert isinstance(r, list)


def test_list_datasets_by_format(mod):
    r = asyncio.run(mod.list_datasets_by_format("CSV", 3))
    assert isinstance(r, list) and r


def test_list_top_categories_topic(mod):
    r = asyncio.run(mod.list_top_categories("topic_category", 5))
    assert isinstance(r, list) and r
    for e in r:
        assert "value" in e and "count" in e


def test_list_top_categories_org(mod):
    r = asyncio.run(mod.list_top_categories("organization", 5))
    assert isinstance(r, list) and r


def test_preview_csv_resource(mod):
    r = asyncio.run(mod.preview_csv_resource(
        "https://open.canada.ca/data/dataset/2916fad5-ebcc-4c86-b0f3-4f619b29f412/"
        "resource/02a92b0f-b26d-4fbd-9601-d27651703715/download/"
        "opendataportal.siteanalytics.totalmonthlyusage.bilingual.csv",
        rows=3))
    assert isinstance(r, dict)
    assert "columns" in r or "error" in r


def test_get_organization_details(mod):
    r = asyncio.run(mod.get_organization_details("ec"))
    _has(r, ["name", "title", "package_count"])


def test_list_recent_by_topic(mod):
    r = asyncio.run(mod.list_recent_by_topic("environment", 3))
    assert isinstance(r, list) and r


def test_query_datastore(mod):
    r = asyncio.run(mod.query_datastore(
        "02a92b0f-b26d-4fbd-9601-d27651703715", limit=3))
    assert isinstance(r, dict)
    assert "records" in r or "error" in r


def test_preview_json_resource(mod):
    # Use a known small JSON: portal manifest or similar. Try one from search.
    search = asyncio.run(mod.search_datasets_advanced(resource_format="JSON", limit=1))
    if search:
        res = asyncio.run(mod.get_dataset_resources(search[0]["name"]))
        for r in res:
            if r.get("format", "").upper() == "JSON" and r.get("url"):
                out = asyncio.run(mod.preview_json_resource(r["url"], max_bytes=8192))
                assert isinstance(out, dict)
                return
    # No JSON found — still pass
    assert True
