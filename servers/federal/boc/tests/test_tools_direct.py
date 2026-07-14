"""Live integration tests for the boc-rates MCP server.

Direct-import (no subprocess). Hits the live BoC Valet API.
"""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

import pytest

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


@pytest.fixture(scope="session")
def mod():
    spec = importlib.util.spec_from_file_location("boc_main", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _has_keys(d, keys):
    assert isinstance(d, dict), f"expected dict, got {type(d).__name__}"
    missing = [k for k in keys if k not in d]
    assert not missing, f"missing {missing} in {list(d.keys())}"


# ── Happy paths ─────────────────────────────────────────────────────────

def test_get_policy_rate(mod):
    r = asyncio.run(mod.get_policy_rate())
    _has_keys(r, ["rate_pct", "date", "series"])
    assert r["rate_pct"] is not None


def test_get_prime_rate(mod):
    r = asyncio.run(mod.get_prime_rate())
    _has_keys(r, ["rate_pct", "date"])
    assert r["rate_pct"] is not None


def test_get_bond_yields(mod):
    r = asyncio.run(mod.get_bond_yields())
    _has_keys(r, ["yields_pct", "as_of"])
    for tenor in ("2yr", "5yr", "10yr", "long"):
        assert tenor in r["yields_pct"], f"missing {tenor}"


def test_get_cpi(mod):
    r = asyncio.run(mod.get_cpi())
    _has_keys(r, ["values", "as_of"])


def test_get_exchange_rate(mod):
    r = asyncio.run(mod.get_exchange_rate("USD/CAD"))
    _has_keys(r, ["pair", "rate", "date"])
    assert r["rate"] is not None
    assert r["pair"] == "USD/CAD"


def test_get_exchange_rate_history(mod):
    r = asyncio.run(mod.get_exchange_rate_history("EUR/CAD", "2026-06-01", "2026-06-10"))
    assert isinstance(r, list) and r
    for entry in r:
        assert "date" in entry and "rate" in entry


def test_list_boc_series(mod):
    r = asyncio.run(mod.list_boc_series("CPI", 5))
    assert isinstance(r, list) and r
    for entry in r:
        assert "name" in entry


def test_get_boc_series_info(mod):
    r = asyncio.run(mod.get_boc_series_info("FXUSDCAD"))
    _has_keys(r, ["name", "label"])
    assert r["name"] == "FXUSDCAD"


def test_get_boc_observations_recent(mod):
    r = asyncio.run(mod.get_boc_observations("FXUSDCAD", recent=3))
    assert isinstance(r, list) and len(r) == 3
    for entry in r:
        assert "date" in entry and "value" in entry


def test_get_boc_observations_range(mod):
    r = asyncio.run(mod.get_boc_observations("V80691310",
                                              start_date="2020-01-01",
                                              end_date="2020-06-30"))
    assert isinstance(r, list) and r


# ── Error paths ─────────────────────────────────────────────────────────

def test_get_exchange_rate_bad_pair(mod):
    r = asyncio.run(mod.get_exchange_rate("banana"))
    assert "error" in r


def test_get_boc_series_info_bad_series(mod):
    r = asyncio.run(mod.get_boc_series_info("ZZZ_NONEXISTENT"))
    assert "error" in r


def test_get_boc_observations_bad_series(mod):
    r = asyncio.run(mod.get_boc_observations("ZZZ_NONEXISTENT", recent=1))
    assert isinstance(r, dict) and "error" in r


def test_get_corra(mod):
    r = asyncio.run(mod.get_corra())
    _has_keys(r, ["rate_pct", "date", "series"])
    assert r["rate_pct"] is not None


def test_get_treasury_bill_yields(mod):
    r = asyncio.run(mod.get_treasury_bill_yields())
    _has_keys(r, ["yields_pct", "as_of"])
    for tenor in ("1_month", "3_month", "6_month", "1_year"):
        assert tenor in r["yields_pct"]


def test_get_real_return_bond_yield(mod):
    r = asyncio.run(mod.get_real_return_bond_yield())
    _has_keys(r, ["yield_pct", "date"])
    assert r["yield_pct"] is not None


def test_get_effective_exchange_rate(mod):
    r = asyncio.run(mod.get_effective_exchange_rate())
    _has_keys(r, ["values", "as_of"])
    assert "broad_nominal" in r["values"]


def test_get_cpi_extended(mod):
    r = asyncio.run(mod.get_cpi())
    for k in ("total_cpi_index", "cpi_trim_yoy_pct", "cpi_common_yoy_pct", "cpi_median_yoy_pct"):
        assert k in r["values"], f"missing {k}"


def test_get_yield_curve_spreads(mod):
    r = asyncio.run(mod.get_yield_curve_spreads())
    _has_keys(r, ["yields_pct", "spreads_bp", "as_of"])
    for k in ("2s10s", "3m10y", "2s5s", "5s30s"):
        assert k in r["spreads_bp"]


def test_get_chartered_bank_rates(mod):
    r = asyncio.run(mod.get_chartered_bank_rates())
    _has_keys(r, ["rates_pct", "as_of"])
    assert "conventional_5yr_mortgage" in r["rates_pct"]


def test_get_gic_rates(mod):
    r = asyncio.run(mod.get_gic_rates())
    _has_keys(r, ["rates_pct", "as_of"])
    for tenor in ("1_year", "3_year", "5_year"):
        assert tenor in r["rates_pct"]


def test_get_monetary_aggregates(mod):
    r = asyncio.run(mod.get_monetary_aggregates())
    _has_keys(r, ["growth_pct_yoy", "as_of"])
    for k in ("M1_plus_yoy", "M1_plus_plus_yoy", "M2_plus_plus_yoy"):
        assert k in r["growth_pct_yoy"]


def test_get_consumer_inflation_expectations(mod):
    r = asyncio.run(mod.get_consumer_inflation_expectations())
    _has_keys(r, ["expected_inflation_pct", "as_of"])


def test_find_bos_series(mod):
    r = asyncio.run(mod.find_bos_series("wage", 5))
    assert isinstance(r, list) and r


def test_find_fsr_series(mod):
    r = asyncio.run(mod.find_fsr_series("mortgage", 5))
    assert isinstance(r, list)
