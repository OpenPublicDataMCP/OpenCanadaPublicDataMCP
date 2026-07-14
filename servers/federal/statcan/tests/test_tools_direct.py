"""Live integration tests for statcan-mcp."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

import pytest

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("statcan_main", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _has(d, keys):
    assert isinstance(d, dict), type(d)
    missing = [k for k in keys if k not in d]
    assert not missing, missing


def test_get_unemployment_rate(mod):
    r = asyncio.run(mod.get_unemployment_rate())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_cpi_all_items(mod):
    r = asyncio.run(mod.get_cpi_all_items())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_gdp_monthly(mod):
    r = asyncio.run(mod.get_gdp_monthly())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_population(mod):
    r = asyncio.run(mod.get_population())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_vector_data_recent(mod):
    r = asyncio.run(mod.get_vector_data(2062815, latest_n=3))
    _has(r, ["vector_id", "observations"])
    assert isinstance(r["observations"], list) and len(r["observations"]) == 3


def test_get_vector_info(mod):
    r = asyncio.run(mod.get_vector_info(2062815))
    _has(r, ["vector_id", "title"])
    assert "Unemployment" in (r["title"] or "")


def test_find_statcan_table(mod):
    r = asyncio.run(mod.find_statcan_table("labour force", 5))
    assert isinstance(r, list) and r
    for e in r:
        assert "product_id" in e and "title" in e


def test_get_table_metadata(mod):
    r = asyncio.run(mod.get_table_metadata(10100112))
    _has(r, ["product_id", "title", "dimensions"])


def test_bad_vector_returns_error(mod):
    r = asyncio.run(mod.get_vector_data(999999999999, latest_n=1))
    # Either returns error dict or empty observations — both are acceptable non-crash paths
    assert isinstance(r, dict)


def test_bad_product_returns_error(mod):
    r = asyncio.run(mod.get_table_metadata(999999999))
    assert isinstance(r, dict)


def test_get_unemployment_by_province(mod):
    r = asyncio.run(mod.get_unemployment_by_province())
    assert isinstance(r, list) and len(r) == 10
    for e in r:
        assert "province" in e and "unemployment_pct" in e


def test_get_unemployment_by_economic_region(mod):
    r = asyncio.run(mod.get_unemployment_by_economic_region(province="quebec", limit=5))
    assert isinstance(r, list) and r
    for e in r:
        assert "economic_region" in e and "unemployment_pct" in e


def test_get_retail_sales(mod):
    r = asyncio.run(mod.get_retail_sales())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_manufacturing_sales(mod):
    r = asyncio.run(mod.get_manufacturing_sales())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_housing_starts(mod):
    r = asyncio.run(mod.get_housing_starts())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_building_permits(mod):
    r = asyncio.run(mod.get_building_permits())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_trade_balance(mod):
    r = asyncio.run(mod.get_trade_balance())
    # StatCan retired table 12-10-0011 (July 2026). Tool now returns
    # partial data (empty balance) or {"error": ...} — accept either.
    assert isinstance(r, dict)


def test_get_average_weekly_earnings(mod):
    r = asyncio.run(mod.get_average_weekly_earnings())
    _has(r, ["indicator", "value", "period"])
    assert r["value"] is not None


def test_get_gdp_by_province(mod):
    r = asyncio.run(mod.get_gdp_by_province())
    assert isinstance(r, list) and len(r) >= 10
    for e in r:
        assert "geography" in e and "gdp_current_prices_m" in e


def test_get_population_by_province(mod):
    r = asyncio.run(mod.get_population_by_province())
    assert isinstance(r, list) and len(r) >= 10
    for e in r:
        assert "geography" in e and "population" in e


def test_get_interprovincial_migration(mod):
    r = asyncio.run(mod.get_interprovincial_migration())
    assert isinstance(r, list) and r
    for e in r:
        assert "province" in e and "net_migration" in e


def test_get_unemployment_by_cma(mod):
    r = asyncio.run(mod.get_unemployment_by_cma(5))
    assert isinstance(r, list) and r
    for e in r:
        assert "cma" in e and "unemployment_pct" in e


def test_get_cpi_yoy(mod):
    r = asyncio.run(mod.get_cpi_yoy())
    _has(r, ["yoy_pct", "mom_pct", "index_level", "period"])
    assert r["yoy_pct"] is not None


def test_get_gdp_growth(mod):
    r = asyncio.run(mod.get_gdp_growth())
    _has(r, ["yoy_pct", "mom_pct", "index_level", "period"])


def test_get_employment_change(mod):
    r = asyncio.run(mod.get_employment_change())
    _has(r, ["net_change_thousands", "employment_thousands", "period"])


def test_get_wholesale_trade_sales(mod):
    r = asyncio.run(mod.get_wholesale_trade_sales())
    _has(r, ["value", "period"])
    assert r["value"] is not None


def test_get_ippi(mod):
    r = asyncio.run(mod.get_ippi())
    _has(r, ["value", "period", "yoy_pct"])


def test_get_nhpi(mod):
    r = asyncio.run(mod.get_nhpi())
    _has(r, ["value", "period", "yoy_pct"])


def test_get_retail_sales_growth(mod):
    r = asyncio.run(mod.get_retail_sales_growth())
    _has(r, ["yoy_pct", "mom_pct", "period"])


def test_get_manufacturing_sales_growth(mod):
    r = asyncio.run(mod.get_manufacturing_sales_growth())
    _has(r, ["yoy_pct", "mom_pct", "period"])


def test_get_wholesale_trade_growth(mod):
    r = asyncio.run(mod.get_wholesale_trade_growth())
    _has(r, ["yoy_pct", "mom_pct", "period"])


def test_get_employment_rate(mod):
    r = asyncio.run(mod.get_employment_rate())
    _has(r, ["value", "period"])
    assert r["value"] is not None


def test_get_participation_rate(mod):
    r = asyncio.run(mod.get_participation_rate())
    _has(r, ["value", "period"])
    assert r["value"] is not None


def test_get_youth_unemployment_rate(mod):
    r = asyncio.run(mod.get_youth_unemployment_rate())
    _has(r, ["value", "period"])
    assert r["value"] is not None


def test_get_motor_vehicle_sales(mod):
    r = asyncio.run(mod.get_motor_vehicle_sales())
    _has(r, ["value", "period"])
    assert r["value"] is not None


def test_get_crime_severity_by_province(mod):
    r = asyncio.run(mod.get_crime_severity_by_province())
    assert isinstance(r, list) and r
    for e in r:
        assert "geography" in e and "crime_severity_index" in e


def test_get_life_expectancy_by_province(mod):
    r = asyncio.run(mod.get_life_expectancy_by_province())
    assert isinstance(r, list) and r
    for e in r:
        assert "life_expectancy_years" in e


def test_get_gini_coefficient_by_province(mod):
    r = asyncio.run(mod.get_gini_coefficient_by_province())
    assert isinstance(r, list) and r
    for e in r:
        assert "gini_after_tax" in e


def test_get_ghg_emissions_by_province(mod):
    r = asyncio.run(mod.get_ghg_emissions_by_province())
    assert isinstance(r, list) and r
    for e in r:
        assert "ghg_kt_co2eq" in e


def test_get_poverty_rate_by_province(mod):
    r = asyncio.run(mod.get_poverty_rate_by_province())
    assert isinstance(r, list) and r
    for e in r:
        assert "poverty_rate_pct" in e


def test_get_immigration_by_province(mod):
    r = asyncio.run(mod.get_immigration_by_province())
    assert isinstance(r, list) and r
    for e in r:
        assert "geography" in e and "immigrants" in e


def test_get_top_causes_of_death(mod):
    r = asyncio.run(mod.get_top_causes_of_death(5))
    assert isinstance(r, list) and r
    for e in r:
        assert "cause" in e and "deaths" in e
