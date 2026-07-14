"""Bank of Canada rates + FX MCP server.

Wraps the BoC Valet API (https://www.bankofcanada.ca/valet/) — no auth.

Covers:
- Policy rate (Bank Rate / overnight target)
- Prime rate (chartered banks)
- FX daily exchange rates
- Government of Canada benchmark bond yields (2 / 5 / 10 / long)
- CPI (total + CPI-trim)
- Ad-hoc series search over ~15,000 published time-series
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://www.bankofcanada.ca/valet"
TIMEOUT = 15.0
UA = {"User-Agent": "boc-rates-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("boc-rates")


def safe_tool(_fn=None, /):
    """Turn any exception into a structured {'error': ...} response."""
    def _wrap(fn):
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            try:
                return await fn(*args, **kwargs)
            except httpx.TimeoutException:
                err = f"upstream timeout after {TIMEOUT}s"
            except httpx.HTTPStatusError as e:
                err = f"upstream HTTP {e.response.status_code}"
            except httpx.RequestError as e:
                err = f"network error: {type(e).__name__}"
            except Exception as e:
                err = f"internal: {type(e).__name__}: {e}"[:200]
            return {"error": err}
        return mcp.tool()(wrapper)
    return _wrap(_fn) if _fn is not None else _wrap


async def _get(path: str, params: dict | None = None) -> dict:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{BASE}{path}", params=params or {})
        r.raise_for_status()
    return r.json()


def _latest_value(payload: dict, series: str):
    for obs in reversed(payload.get("observations", [])):
        entry = obs.get(series)
        if entry and entry.get("v") is not None:
            return obs.get("d"), entry.get("v")
    return None, None


# ── Search + generic access ──────────────────────────────────────────────

@safe_tool
async def list_boc_series(query: str, limit: int = 10) -> list[dict]:
    """Search the ~15,000 BoC published time-series by name or label.

    Case-insensitive substring match against the series code and label.
    Use the returned `name` field as input to get_boc_observations.
    """
    q = query.strip().lower()
    d = await _get("/lists/series/json")
    out = []
    for name, meta in d.get("series", {}).items():
        label = (meta.get("label") or "")
        if q in name.lower() or q in label.lower():
            out.append({"name": name, "label": label, "description": meta.get("description")})
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_boc_series_info(series_name: str) -> dict:
    """Metadata for one BoC series: label, description, dimension."""
    d = await _get(f"/series/{series_name}/json")
    detail = d.get("seriesDetails") or {}
    return {
        "name": detail.get("name", series_name),
        "label": detail.get("label"),
        "description": detail.get("description"),
        "link": detail.get("link"),
    }


@safe_tool
async def get_boc_observations(series_name: str, start_date: str | None = None,
                               end_date: str | None = None, recent: int | None = None) -> list[dict]:
    """Time series observations for a BoC series.

    Provide either a date range (`start_date`/`end_date`, YYYY-MM-DD) or
    `recent=N` to fetch the N most-recent values. If neither, returns
    the most recent 10 values.
    """
    params = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    if recent:
        params["recent"] = recent
    if not params:
        params["recent"] = 10
    d = await _get(f"/observations/{series_name}/json", params)
    return [{"date": o.get("d"), "value": o.get(series_name, {}).get("v")}
            for o in d.get("observations", [])]


# ── Headline rates + FX ──────────────────────────────────────────────────

@safe_tool
async def get_policy_rate() -> dict:
    """Current Bank of Canada target for the overnight rate (Bank Rate).

    Series V80691310. Updated on decision days.
    """
    d = await _get("/observations/V80691310/json", {"recent": 1})
    date, val = _latest_value(d, "V80691310")
    return {"rate_pct": float(val) if val else None, "date": date,
            "series": "V80691310", "label": "Target for the overnight rate (Bank Rate)"}


@safe_tool
async def get_prime_rate() -> dict:
    """Canadian prime lending rate (chartered banks).

    Series V80691311. Updated when banks move.
    """
    d = await _get("/observations/V80691311/json", {"recent": 1})
    date, val = _latest_value(d, "V80691311")
    return {"rate_pct": float(val) if val else None, "date": date,
            "series": "V80691311", "label": "Canadian prime rate"}


@safe_tool
async def get_bond_yields() -> dict:
    """Government of Canada benchmark bond yields — 2y, 5y, 10y, long-term.

    Daily values (business days). Useful for tracking the yield curve.
    """
    series = {
        "2yr":  "BD.CDN.2YR.DQ.YLD",
        "5yr":  "BD.CDN.5YR.DQ.YLD",
        "10yr": "BD.CDN.10YR.DQ.YLD",
        "long": "BD.CDN.LONG.DQ.YLD",
    }
    out = {"as_of": None, "yields_pct": {}}
    for tenor, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["yields_pct"][tenor] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


@safe_tool
async def get_cpi() -> dict:
    """Latest Canadian CPI: total + core index + all three BoC preferred
    core measures (trim, common, median), YoY %.

    Monthly release. Index levels are cumulative (~2002=100 base);
    YoY measures are percentage changes.
    """
    series = {
        "total_cpi_index":   "V41690973",
        "core_cpi_index":    "V41693242",
        "cpi_trim_yoy_pct":  "CPI_TRIM",
        "cpi_common_yoy_pct": "CPI_COMMON",
        "cpi_median_yoy_pct": "CPI_MEDIAN",
    }
    out = {"as_of": None, "values": {}}
    for k, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["values"][k] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


@safe_tool
async def get_corra() -> dict:
    """Canadian Overnight Repo Rate Average (CORRA).

    Series AVG.INTWO. Daily. Overnight benchmark rate published by BoC —
    the replacement for CDOR and the anchor for CAD financial markets.
    """
    d = await _get("/observations/AVG.INTWO/json", {"recent": 1})
    date, val = _latest_value(d, "AVG.INTWO")
    return {"rate_pct": float(val) if val else None, "date": date,
            "series": "AVG.INTWO", "label": "CORRA — Canadian Overnight Repo Rate Average"}


@safe_tool
async def get_treasury_bill_yields() -> dict:
    """Government of Canada Treasury bill yields — 1m / 3m / 6m / 1y.

    Daily values.
    """
    series = {
        "1_month": "V80691342",
        "3_month": "V80691344",
        "6_month": "V80691345",
        "1_year":  "V80691346",
    }
    out = {"as_of": None, "yields_pct": {}}
    for tenor, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["yields_pct"][tenor] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


@safe_tool
async def get_real_return_bond_yield() -> dict:
    """Long-term real return bond (RRB) yield.

    Real (after-inflation) yield on inflation-linked GoC bonds. Series
    BD.CDN.RRB.DQ.YLD. Daily.
    """
    d = await _get("/observations/BD.CDN.RRB.DQ.YLD/json", {"recent": 1})
    date, val = _latest_value(d, "BD.CDN.RRB.DQ.YLD")
    return {"yield_pct": float(val) if val else None, "date": date,
            "series": "BD.CDN.RRB.DQ.YLD", "label": "Real Return Bonds yield: long-term"}


@safe_tool
async def get_effective_exchange_rate() -> dict:
    """Canadian Effective Exchange Rate (CEER) — trade-weighted CAD index.

    Broader measure than a single FX pair. `broad_nominal` covers all
    major trade partners in daily nominal terms; `broad_nominal_ex_usd`
    strips out the US dollar to focus on non-US pairs.
    """
    series = {
        "broad_nominal":         "CEER_BROADN",
        "broad_nominal_ex_usd":  "CEER_BROADN_XUS",
    }
    out = {"as_of": None, "values": {}}
    for k, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["values"][k] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


@safe_tool
async def get_exchange_rate(pair: str) -> dict:
    """Latest daily average exchange rate.

    pair: like 'USD/CAD', 'EUR/CAD', 'GBP/CAD'. BoC publishes CAD as the
    quote currency in most series (i.e. FX{FROM}CAD). Case insensitive.
    """
    a, _, b = pair.upper().partition("/")
    if not a or not b:
        return {"error": f"invalid pair '{pair}'; expected format like 'USD/CAD'"}
    series = f"FX{a}{b}"
    d = await _get(f"/observations/{series}/json", {"recent": 1})
    detail = d.get("seriesDetail", {}).get(series, {})
    date, val = _latest_value(d, series)
    return {
        "pair": pair.upper(),
        "series": series,
        "rate": float(val) if val else None,
        "date": date,
        "label": detail.get("label"),
    }


@safe_tool
async def get_exchange_rate_history(pair: str, start_date: str, end_date: str | None = None) -> list[dict]:
    """Historical daily FX rates over a date range.

    pair: like 'USD/CAD'. Dates in 'YYYY-MM-DD'.
    """
    a, _, b = pair.upper().partition("/")
    series = f"FX{a}{b}"
    params = {"start_date": start_date}
    if end_date:
        params["end_date"] = end_date
    d = await _get(f"/observations/{series}/json", params)
    return [{"date": o.get("d"), "rate": float(o.get(series, {}).get("v") or 0) or None}
            for o in d.get("observations", [])]


# ── Yield curve spreads (computed from bond + T-bill yields) ────────────

@safe_tool
async def get_yield_curve_spreads() -> dict:
    """Key GoC yield curve spreads used by fixed-income desks + recession watchers.

    Computed from existing bond + T-bill yield series. Negative spreads
    (inversions) are historically a recession signal.
    - `2s10s`: 10yr - 2yr (classic recession indicator)
    - `3m10y`: 10yr - 3m T-bill (Fed's preferred inversion measure)
    - `2s5s`: 5yr - 2yr (short-end curve steepness)
    - `5s30s`: 30yr proxy (long) - 5yr
    """
    series = {
        "2yr":  "BD.CDN.2YR.DQ.YLD",
        "5yr":  "BD.CDN.5YR.DQ.YLD",
        "10yr": "BD.CDN.10YR.DQ.YLD",
        "long": "BD.CDN.LONG.DQ.YLD",
        "3m":   "V80691344",
    }
    vals: dict[str, float] = {}
    date = None
    for k, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        obs_date, val = _latest_value(d, s)
        vals[k] = float(val) if val else None
        date = date or obs_date
    def diff(a, b):
        if vals.get(a) is None or vals.get(b) is None:
            return None
        return round(vals[a] - vals[b], 3)
    return {
        "as_of": date,
        "yields_pct": vals,
        "spreads_bp": {
            "2s10s": diff("10yr", "2yr") * 100 if diff("10yr", "2yr") is not None else None,
            "3m10y": diff("10yr", "3m")  * 100 if diff("10yr", "3m")  is not None else None,
            "2s5s":  diff("5yr", "2yr")  * 100 if diff("5yr", "2yr")  is not None else None,
            "5s30s": diff("long", "5yr") * 100 if diff("long", "5yr") is not None else None,
        },
        "note": "Spreads in basis points. Negative = inversion.",
    }


# ── Chartered bank rates (posted) ───────────────────────────────────────

@safe_tool
async def get_chartered_bank_rates() -> dict:
    """Chartered bank posted rates: mortgages, personal terms, savings.

    Posted rates. Actual offered rates are usually lower (discount off
    posted).
    """
    series = {
        "conventional_5yr_mortgage": "V80691335",
        "personal_5yr_fixed_term":   "V80691336",
        "daily_savings_over_100k":   "V80691337",
        "non_chequable_savings":     "V80691338",
    }
    out = {"as_of": None, "rates_pct": {}}
    for k, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["rates_pct"][k] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


@safe_tool
async def get_gic_rates() -> dict:
    """Chartered bank GIC (Guaranteed Investment Certificate) rates — 1y / 3y / 5y."""
    series = {
        "1_year": "V80691339",
        "3_year": "V80691340",
        "5_year": "V80691341",
    }
    out = {"as_of": None, "rates_pct": {}}
    for k, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["rates_pct"][k] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


# ── Monetary aggregates ─────────────────────────────────────────────────

@safe_tool
async def get_monetary_aggregates() -> dict:
    """Year-over-year growth in Canadian money supply aggregates.

    - M1+ = currency + demand deposits + non-personal chequable
    - M1++ = M1+ + non-personal non-chequable
    - M2++ = M2 + non-personal + non-bank deposits + savings bonds

    Series report YoY % growth. Historically used for monetary-supply
    targeting; today mostly of research/monetarist interest.
    """
    series = {
        "M1_plus_yoy":       "M1P_12MTH",
        "M1_plus_plus_yoy":  "M1PP_12MTH",
        "M2_plus_plus_yoy":  "M2PP_12MTH",
    }
    out = {"as_of": None, "growth_pct_yoy": {}}
    for k, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["growth_pct_yoy"][k] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


# ── Consumer inflation expectations (CES) ───────────────────────────────

@safe_tool
async def get_consumer_inflation_expectations() -> dict:
    """1-year-ahead consumer inflation expectations by demographic slice.

    From the BoC Consumer Expectations Survey (CES). Quarterly.
    Cohorts: age 18-24 / 25-54 / 55+ and education tiers.
    """
    series = {
        "age_18_24":         "CES_C1A_SHORT_TERM_Y",
        "age_25_54":         "CES_C1A_SHORT_TERM_P",
        "age_55_plus":       "CES_C1A_SHORT_TERM_S",
        "university_grad":   "CES_C1B_SHORT_TERM_B",
        "some_college":      "CES_C1B_SHORT_TERM_C",
    }
    out = {"as_of": None, "expected_inflation_pct": {}}
    for k, s in series.items():
        d = await _get(f"/observations/{s}/json", {"recent": 1})
        date, val = _latest_value(d, s)
        out["expected_inflation_pct"][k] = float(val) if val else None
        out["as_of"] = date or out["as_of"]
    return out


# ── BOS + FSR search (per-report series naming — no persistent 'latest') ─

@safe_tool
async def find_bos_series(topic: str, limit: int = 15) -> list[dict]:
    """Search Business Outlook Survey (BOS) series by topic substring.

    BoC re-publishes BOS series per report (e.g. BOSBG_2024Q4_C1_S1).
    There is no single 'latest indicator' series — pass a topic like
    'wage', 'sales', 'inflation' and get matching series across quarters,
    then call get_boc_observations on the specific series you want.
    """
    q = topic.strip().lower()
    d = await _get("/lists/series/json")
    matches = []
    for name, meta in d.get("series", {}).items():
        if not name.startswith(("BOS", "MPR_")):
            continue
        label = (meta.get("label") or "")
        if q in name.lower() or q in label.lower():
            matches.append({"name": name, "label": label})
            if len(matches) >= limit:
                break
    return matches


@safe_tool
async def find_fsr_series(topic: str, limit: int = 15) -> list[dict]:
    """Search Financial Stability Report (FSR) series by topic substring.

    Like BOS, FSR re-publishes series per report. Use this to find the
    right series name, then call get_boc_observations on it.
    """
    q = topic.strip().lower()
    d = await _get("/lists/series/json")
    matches = []
    for name, meta in d.get("series", {}).items():
        if not name.startswith("FSR_"):
            continue
        label = (meta.get("label") or "")
        if q in name.lower() or q in label.lower():
            matches.append({"name": name, "label": label})
            if len(matches) >= limit:
                break
    return matches


if __name__ == "__main__":
    mcp.run()
