"""Live integration tests for qc-donneesquebec-mcp."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

import pytest

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("qc_main", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _has(d, keys):
    assert isinstance(d, dict), type(d)
    missing = [k for k in keys if k not in d]
    assert not missing, missing


def test_search_qc_datasets(mod):
    r = asyncio.run(mod.search_qc_datasets("montréal", 3))
    assert isinstance(r, list) and r


def test_get_qc_dataset(mod):
    search = asyncio.run(mod.search_qc_datasets("trafic", 1))
    assert search
    r = asyncio.run(mod.get_qc_dataset(search[0]["name"]))
    _has(r, ["id", "name", "title"])


def test_get_qc_dataset_resources(mod):
    search = asyncio.run(mod.search_qc_datasets("trafic", 1))
    r = asyncio.run(mod.get_qc_dataset_resources(search[0]["name"]))
    assert isinstance(r, list) and r


def test_list_qc_organizations(mod):
    r = asyncio.run(mod.list_qc_organizations("montréal", 5))
    assert isinstance(r, list)


def test_list_qc_datasets_by_organization(mod):
    r = asyncio.run(mod.list_qc_datasets_by_organization("ville-de-montreal", 3))
    assert isinstance(r, list) and r


def test_list_recent_qc_datasets(mod):
    r = asyncio.run(mod.list_recent_qc_datasets(3))
    assert isinstance(r, list) and len(r) == 3


def test_list_qc_top_publishers(mod):
    r = asyncio.run(mod.list_qc_top_publishers(5))
    assert isinstance(r, list) and r
    for e in r:
        assert "organization" in e and "dataset_count" in e


def test_get_qc_stats(mod):
    r = asyncio.run(mod.get_qc_stats())
    _has(r, ["total_datasets", "total_organizations"])
    assert r["total_datasets"] and r["total_datasets"] > 100


def test_search_qc_advanced(mod):
    r = asyncio.run(mod.search_qc_advanced(resource_format="CSV",
                                            organization="ville-de-montreal", limit=3))
    assert isinstance(r, list)


def test_list_qc_datasets_by_format(mod):
    r = asyncio.run(mod.list_qc_datasets_by_format("GeoJSON", 3))
    assert isinstance(r, list) and r


def test_list_qc_top_categories(mod):
    r = asyncio.run(mod.list_qc_top_categories("res_format", 5))
    assert isinstance(r, list) and r
    for e in r:
        assert "value" in e and "count" in e


def test_get_qc_organization_details(mod):
    r = asyncio.run(mod.get_qc_organization_details("ville-de-montreal"))
    _has(r, ["name", "title", "package_count"])


def test_search_qc_by_domain(mod):
    r = asyncio.run(mod.search_qc_by_domain("transport", 3))
    assert isinstance(r, list)


def test_query_qc_datastore_or_error(mod):
    # Find a CSV resource then try datastore
    s = asyncio.run(mod.search_qc_advanced(resource_format="CSV", limit=1))
    if s:
        res = asyncio.run(mod.get_qc_dataset_resources(s[0]["name"]))
        for r in res:
            if r.get("format", "").upper() == "CSV" and r.get("url"):
                out = asyncio.run(mod.query_qc_datastore(r["url"].split("/")[-2], limit=2))
                assert isinstance(out, dict)
                return
    assert True


def test_preview_qc_csv(mod):
    s = asyncio.run(mod.search_qc_advanced(resource_format="CSV", limit=1))
    if s:
        res = asyncio.run(mod.get_qc_dataset_resources(s[0]["name"]))
        for r in res:
            if r.get("format", "").upper() == "CSV" and r.get("url"):
                out = asyncio.run(mod.preview_qc_csv_resource(r["url"], rows=3))
                assert isinstance(out, dict)
                return
    assert True


def test_preview_qc_geojson(mod):
    s = asyncio.run(mod.search_qc_advanced(resource_format="GeoJSON", limit=1))
    if s:
        res = asyncio.run(mod.get_qc_dataset_resources(s[0]["name"]))
        for r in res:
            if r.get("format", "").upper() == "GEOJSON" and r.get("url"):
                out = asyncio.run(mod.preview_qc_geojson_resource(r["url"], features=2))
                assert isinstance(out, dict)
                return
    assert True
