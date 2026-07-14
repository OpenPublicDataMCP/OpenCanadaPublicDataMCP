"""Statistics Canada MCP server.

Wraps the StatCan Web Data Service (WDS) — no auth.
https://www.statcan.gc.ca/en/developers/wds

Covers headline economic + demographic indicators (LFS unemployment,
CPI, GDP, population) plus a generic vector/cube search that can reach
any of the ~8,200 published tables.
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://www150.statcan.gc.ca/t1/wds/rest"
TIMEOUT = 20.0
UA = {"User-Agent": "statcan-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("statcan")


def safe_tool(_fn=None, /):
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


async def _post(path: str, payload) -> list:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.post(f"{BASE}{path}", json=payload)
        r.raise_for_status()
    return r.json()


async def _get(path: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{BASE}{path}", params=params or {})
        r.raise_for_status()
    return r.json()


def _latest_point(entry: dict) -> tuple[str | None, float | None]:
    o = entry.get("object", {})
    pts = o.get("vectorDataPoint") or []
    if not pts:
        return None, None
    last = pts[-1]
    return last.get("refPer"), last.get("value")


# ── Generic vector/cube tools ────────────────────────────────────────────

@safe_tool
async def get_vector_data(vector_id: int, latest_n: int = 12) -> dict:
    """Time-series values for a StatCan vector (individual data series).

    vector_id: integer without the leading 'v' (e.g. 2062815).
    latest_n: how many most-recent observations to return.
    """
    d = await _post("/getDataFromVectorsAndLatestNPeriods",
                     [{"vectorId": vector_id, "latestN": latest_n}])
    if not d:
        return {"error": f"no data for vector v{vector_id}"}
    o = d[0].get("object") or {}
    return {
        "vector_id": vector_id,
        "product_id": o.get("productId"),
        "coordinate": o.get("coordinate"),
        "observations": [
            {"period": p.get("refPer"), "value": p.get("value")}
            for p in o.get("vectorDataPoint", [])
        ],
    }


@safe_tool
async def get_vector_info(vector_id: int) -> dict:
    """Metadata for a StatCan vector: title, unit of measure, frequency."""
    d = await _post("/getSeriesInfoFromVector", [{"vectorId": vector_id}])
    if not d:
        return {"error": f"no info for vector v{vector_id}"}
    o = d[0].get("object") or {}
    return {
        "vector_id": vector_id,
        "product_id": o.get("productId"),
        "title": o.get("SeriesTitleEn"),
        "unit_of_measure": o.get("memberUomEn"),
        "coordinate": o.get("coordinate"),
        "frequency_code": o.get("frequencyCode"),
        "start_reference_period": o.get("startReferencePeriod"),
        "end_reference_period": o.get("endReferencePeriod"),
    }


@safe_tool
async def find_statcan_table(query: str, limit: int = 15) -> list[dict]:
    """Search StatCan published tables (cubes) by title substring.

    ~8,200 tables cover every economic and demographic domain. Case-
    insensitive substring match against the English cube title.
    Returns product IDs to use with get_table_metadata.
    """
    q = query.strip().lower()
    d = await _get("/getAllCubesListLite")
    out = []
    for cube in d:
        title = cube.get("cubeTitleEn") or ""
        if q in title.lower():
            out.append({
                "product_id": cube.get("productId"),
                "title": title,
                "release_time": cube.get("releaseTime"),
                "frequency_code": cube.get("frequencyCode"),
            })
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_table_metadata(product_id: int) -> dict:
    """Metadata for a StatCan table: dimensions, geography, dates."""
    d = await _post("/getCubeMetadata", [{"productId": product_id}])
    if not d:
        return {"error": f"no metadata for productId {product_id}"}
    o = d[0].get("object") or {}
    return {
        "product_id": product_id,
        "title": o.get("cubeTitleEn"),
        "release_time": o.get("releaseTime"),
        "start_reference_period": o.get("cubeStartDate"),
        "end_reference_period": o.get("cubeEndDate"),
        "frequency_code": o.get("frequencyCode"),
        "subject_codes": o.get("subjectCode"),
        "dimensions": [
            {"name": dim.get("dimensionNameEn"),
             "position": dim.get("dimensionPositionId"),
             "member_count": len(dim.get("member") or [])}
            for dim in (o.get("dimension") or [])
        ],
    }


# ── Headline indicators ─────────────────────────────────────────────────

async def _headline(vector_id: int, label: str, latest_n: int = 1) -> dict:
    d = await _post("/getDataFromVectorsAndLatestNPeriods",
                     [{"vectorId": vector_id, "latestN": latest_n}])
    if not d:
        return {"error": f"no data for {label}"}
    period, value = _latest_point(d[0])
    return {"indicator": label, "value": value, "period": period, "vector_id": vector_id}


@safe_tool
async def get_unemployment_rate() -> dict:
    """Canadian unemployment rate — headline, seasonally adjusted, 15+.

    Vector 2062815 (LFS). Monthly. Percentage.
    """
    return await _headline(2062815, "Unemployment rate (%, SA, 15+)")


@safe_tool
async def get_cpi_all_items() -> dict:
    """Consumer Price Index, Canada, all items, monthly.

    Vector 41690914. Index level (2002=100).
    """
    return await _headline(41690914, "CPI all-items, Canada (index, 2002=100)")


@safe_tool
async def get_gdp_monthly() -> dict:
    """Monthly real GDP, all industries, chained 2017 dollars, SAAR.

    Vector 65201210. Index level.
    """
    return await _headline(65201210, "Monthly GDP, all industries (index, chained 2017$, SAAR)")


@safe_tool
async def get_population() -> dict:
    """Population estimate for Canada.

    Vector 1. Quarterly. Persons.
    """
    return await _headline(1, "Population, Canada (persons)")


@safe_tool
async def get_by_coordinate(product_id: int, coordinate: str, latest_n: int = 1) -> dict:
    """Fetch values by (product_id, coordinate) — reaches ANY cell in any cube.

    coordinate: dot-delimited member positions per dimension (e.g. '2.7.1.1.1.1'
      for NL / Unemployment rate / Total-Gender / 15+ / Estimate / Seasonally-
      adjusted in the LFS table). Trailing 0s pad to 10 positions.

    Use get_table_metadata to see each dimension's members and their IDs.
    """
    coord = ".".join((coordinate.split(".") + ["0"] * 10)[:10])
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods",
                     [{"productId": product_id, "coordinate": coord, "latestN": latest_n}])
    if not d:
        return {"error": f"no data for product {product_id} coord {coord}"}
    o = d[0].get("object", {})
    return {
        "product_id": product_id,
        "coordinate": coord,
        "observations": [{"period": p.get("refPer"), "value": p.get("value")}
                          for p in o.get("vectorDataPoint", [])],
    }


@safe_tool
async def get_unemployment_by_province() -> list[dict]:
    """LFS unemployment rate for all 10 provinces, latest month, ranked high-to-low.

    Uses table 14-10-0287 (Labour force characteristics, monthly, SA).
    Territories are excluded because monthly SA data isn't published for
    them (sample sizes too small).
    """
    provinces = {
        2:  "Newfoundland and Labrador", 3:  "Prince Edward Island",
        4:  "Nova Scotia",               5:  "New Brunswick",
        6:  "Quebec",                    7:  "Ontario",
        8:  "Manitoba",                  9:  "Saskatchewan",
        10: "Alberta",                   11: "British Columbia",
    }
    coord_to_name = {f"{gid}.7.1.1.1.1.0.0.0.0": name for gid, name in provinces.items()}
    queries = [{"productId": 14100287, "coordinate": c, "latestN": 1} for c in coord_to_name]
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods", queries)
    out = []
    for entry in d:
        o = entry.get("object", {})
        # ← MATCH BY RESPONSE COORDINATE, not by position (WDS reorders responses)
        name = coord_to_name.get(o.get("coordinate", ""))
        pts = o.get("vectorDataPoint") or []
        if name and pts:
            out.append({"province": name,
                        "unemployment_pct": pts[-1].get("value"),
                        "period": pts[-1].get("refPer")})
    return sorted(out, key=lambda x: -(x["unemployment_pct"] or 0))


# ── Tier A headline monthly indicators ──────────────────────────────────

async def _coord_value(product_id: int, coord: str, label: str) -> dict:
    """Single-cell fetch by coordinate. Returns {indicator, value, period}."""
    coord = ".".join((coord.split(".") + ["0"] * 10)[:10])
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods",
                     [{"productId": product_id, "coordinate": coord, "latestN": 1}])
    if not d:
        return {"error": f"no data for {label}"}
    o = d[0].get("object", {})
    pts = o.get("vectorDataPoint") or []
    if not pts:
        return {"error": f"no observations for {label}"}
    last = pts[-1]
    return {"indicator": label, "value": last.get("value"),
            "period": last.get("refPer"), "product_id": product_id, "coordinate": coord}


@safe_tool
async def get_retail_sales() -> dict:
    """Monthly retail sales, Canada, current prices, seasonally adjusted.

    Table 20-10-0067. Value is in millions of dollars.
    """
    return await _coord_value(20100067, "1.1.1", "Retail sales (Canada, SA, current prices, $M)")


@safe_tool
async def get_manufacturing_sales() -> dict:
    """Monthly manufacturing sales, Canada, real 2017 dollars, SA.

    Table 16-10-0013. Value is in millions of dollars.
    """
    return await _coord_value(16100013, "1.1.1", "Manufacturing sales (Canada, SA, 2017$M)")


@safe_tool
async def get_housing_starts() -> dict:
    """Monthly housing starts, Canada, seasonally adjusted at annual rates.

    Table 34-10-0158 (CMHC). Units (thousands, SAAR).
    """
    return await _coord_value(34100158, "1", "Housing starts (Canada, SAAR, thousands of units)")


@safe_tool
async def get_building_permits() -> dict:
    """Monthly building permit values, Canada, seasonally adjusted current dollars.

    Table 34-10-0292. Total residential + non-residential.
    """
    return await _coord_value(34100292, "1.1.1.1.2",
                              "Building permits value (Canada, SA current $M)")


@safe_tool
async def get_trade_balance() -> dict:
    """Monthly merchandise trade balance, Canada, all countries, BoP basis, SA.

    Table 12-10-0011. Also returns exports + imports for context.
    Positive = trade surplus. Millions of dollars.
    """
    exports = await _coord_value(12100011, "1.2.2.2.1", "Exports")
    imports = await _coord_value(12100011, "1.1.2.2.1", "Imports")
    balance = await _coord_value(12100011, "1.3.2.2.1", "Trade balance")
    return {
        "trade_balance_m": balance.get("value"),
        "exports_m": exports.get("value"),
        "imports_m": imports.get("value"),
        "period": balance.get("period"),
        "unit": "millions of CAD (BoP basis, seasonally adjusted, all countries)",
    }


@safe_tool
async def get_average_weekly_earnings() -> dict:
    """Monthly average weekly earnings (all industries, all employees, Canada).

    Table 14-10-0203. Unadjusted for seasonality.
    """
    return await _coord_value(14100203, "1.1.1.2", "Average weekly earnings (Canada, all industries, $)")


# ── Tier A percent-change + more indexes ────────────────────────────────

async def _percent_changes(product_id: int, coord: str, label: str) -> dict:
    """Compute MoM and YoY % from a 13-period index series."""
    coord = ".".join((coord.split(".") + ["0"] * 10)[:10])
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods",
                     [{"productId": product_id, "coordinate": coord, "latestN": 13}])
    if not d:
        return {"error": f"no data for {label}"}
    pts = d[0].get("object", {}).get("vectorDataPoint") or []
    if len(pts) < 13:
        return {"error": f"insufficient history for {label} (got {len(pts)} of 13)"}
    latest = pts[-1]
    prev_m = pts[-2]
    yr_ago = pts[-13]
    v = latest.get("value")
    return {
        "indicator": label,
        "period": latest.get("period") or latest.get("refPer"),
        "index_level": v,
        "mom_pct": round((v / prev_m["value"] - 1) * 100, 2) if prev_m.get("value") else None,
        "yoy_pct": round((v / yr_ago["value"] - 1) * 100, 2) if yr_ago.get("value") else None,
    }


@safe_tool
async def get_cpi_yoy() -> dict:
    """Headline Canadian inflation: CPI all-items YoY and MoM percent changes.

    Table 18-10-0004 (NSA). Values are % changes; index level is also
    returned for reference (2002=100 base).
    """
    return await _percent_changes(18100004, "2.2", "CPI all-items, Canada (NSA)")


@safe_tool
async def get_gdp_growth() -> dict:
    """Monthly GDP MoM and YoY percent changes, all industries, chained 2017$.

    Table 36-10-0434 via vector 65201210. Real GDP index (index level
    also returned).
    """
    d = await _post("/getDataFromVectorsAndLatestNPeriods",
                     [{"vectorId": 65201210, "latestN": 13}])
    if not d:
        return {"error": "no data"}
    pts = d[0].get("object", {}).get("vectorDataPoint") or []
    if len(pts) < 13:
        return {"error": f"insufficient history (got {len(pts)})"}
    v, prev_m, yr_ago = pts[-1], pts[-2], pts[-13]
    return {
        "indicator": "Monthly GDP, real (chained 2017$, SAAR)",
        "period": v.get("refPer"),
        "index_level": v.get("value"),
        "mom_pct": round((v["value"] / prev_m["value"] - 1) * 100, 2) if prev_m.get("value") else None,
        "yoy_pct": round((v["value"] / yr_ago["value"] - 1) * 100, 2) if yr_ago.get("value") else None,
    }


@safe_tool
async def get_employment_change() -> dict:
    """Monthly change in employment (thousands of jobs), Canada, SA.

    Table 14-10-0287. Positive = jobs added; negative = jobs lost.
    Returns both level (last month) and month-over-month change.
    """
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods",
                     [{"productId": 14100287,
                       "coordinate": "1.3.1.1.1.1.0.0.0.0",  # employment, total, 15+, estimate, SA
                       "latestN": 2}])
    if not d:
        return {"error": "no data"}
    pts = d[0].get("object", {}).get("vectorDataPoint") or []
    if len(pts) < 2:
        return {"error": "insufficient history"}
    latest, prev = pts[-1], pts[-2]
    return {
        "period": latest.get("refPer"),
        "employment_thousands": latest.get("value"),
        "prev_month_thousands": prev.get("value"),
        "net_change_thousands": round(latest["value"] - prev["value"], 1),
    }


@safe_tool
async def get_wholesale_trade_sales() -> dict:
    """Monthly wholesale trade sales, Canada, seasonally adjusted (thousands $).

    Table 20-10-0074. Companion to retail sales — measures wholesale.
    """
    return await _coord_value(20100074, "1.1.2",
                              "Wholesale trade sales (Canada, SA, thousands of $)")


@safe_tool
async def get_ippi() -> dict:
    """Industrial Product Price Index (IPPI) — factory-gate inflation.

    Table 18-10-0266. Monthly. Prices Canadian factories charge for
    goods, index level.
    """
    r = await _coord_value(18100266, "1.1", "Industrial Product Price Index (IPPI), Canada")
    # Also compute YoY %
    yoy = await _percent_changes(18100266, "1.1", "IPPI YoY")
    if isinstance(r, dict) and "value" in r:
        r["yoy_pct"] = yoy.get("yoy_pct") if isinstance(yoy, dict) else None
    return r


@safe_tool
async def get_retail_sales_growth() -> dict:
    """Monthly retail sales MoM and YoY percent changes.

    Companion to get_retail_sales (which returns the level).
    """
    return await _percent_changes(20100067, "1.1.1", "Retail sales (Canada, SA)")


@safe_tool
async def get_manufacturing_sales_growth() -> dict:
    """Monthly manufacturing sales MoM and YoY percent changes."""
    return await _percent_changes(16100013, "1.1.1", "Manufacturing sales (Canada, real)")


@safe_tool
async def get_wholesale_trade_growth() -> dict:
    """Monthly wholesale trade sales MoM and YoY percent changes."""
    return await _percent_changes(20100074, "1.1.2", "Wholesale trade sales (Canada, SA)")


@safe_tool
async def get_employment_rate() -> dict:
    """Employment rate: % of population 15+ that is employed.

    Table 14-10-0287. Reported alongside unemployment rate every month.
    """
    return await _coord_value(14100287, "1.9.1.1.1.1",
                              "Employment rate (Canada, 15+, SA, %)")


@safe_tool
async def get_participation_rate() -> dict:
    """Labour force participation rate: % of population 15+ in the labour force.

    Table 14-10-0287.
    """
    return await _coord_value(14100287, "1.8.1.1.1.1",
                              "Participation rate (Canada, 15+, SA, %)")


@safe_tool
async def get_youth_unemployment_rate() -> dict:
    """Youth (15-24) unemployment rate — politically-watched number.

    Table 14-10-0287. Typically ~2× the adult rate.
    """
    return await _coord_value(14100287, "1.7.1.2.1.1",
                              "Youth unemployment rate (Canada, 15-24, SA, %)")


@safe_tool
async def get_motor_vehicle_sales() -> dict:
    """Monthly new motor vehicle unit sales, Canada, seasonally adjusted.

    Table 20-10-0085. Auto industry tracks this closely.
    """
    return await _coord_value(20100085, "1.1.1.1.1.1",
                              "New motor vehicle sales (Canada, units, unadjusted)")


@safe_tool
async def get_nhpi() -> dict:
    """New Housing Price Index (NHPI) — index of new-home prices.

    Table 18-10-0205. Monthly. Total (house + land).
    """
    r = await _coord_value(18100205, "1.1", "New Housing Price Index (NHPI), Canada, total")
    yoy = await _percent_changes(18100205, "1.1", "NHPI YoY")
    if isinstance(r, dict) and "value" in r:
        r["yoy_pct"] = yoy.get("yoy_pct") if isinstance(yoy, dict) else None
    return r


@safe_tool
async def get_unemployment_by_economic_region(province: str | None = None, limit: int = 15) -> list[dict]:
    """LFS unemployment rate by economic region (76 nationwide), ranked.

    Uses table 14-10-0462 (LFS by economic region, 3-month moving average,
    unadjusted). Finer than province-level — Cape Breton, individual NL
    peninsulas, northern QC/ON, etc.

    province: optional filter, matches "province name" substring in the
      economic region name (e.g. 'Quebec' returns only QC regions).
    """
    # Fetch the geography member list from cube metadata
    md = await _post("/getCubeMetadata", [{"productId": 14100462}])
    geos = [(m["memberId"], m["memberNameEn"])
            for dim in md[0]["object"]["dimension"]
            if dim["dimensionPositionId"] == 1
            for m in dim["member"]]
    if province:
        pq = province.strip().lower()
        geos = [(g, n) for g, n in geos if pq in n.lower()]
    coord_to_name = {f"{gid}.8.1.0.0.0.0.0.0.0": name for gid, name in geos}
    queries = [{"productId": 14100462, "coordinate": c, "latestN": 1} for c in coord_to_name]
    # WDS API is capped around 300 queries per call; ours are ≤76
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods", queries)
    out = []
    for entry in d:
        o = entry.get("object", {})
        name = coord_to_name.get(o.get("coordinate", ""))
        pts = o.get("vectorDataPoint") or []
        if name and pts and pts[-1].get("value") is not None:
            out.append({"economic_region": name,
                        "unemployment_pct": pts[-1].get("value"),
                        "period": pts[-1].get("refPer")})
    out.sort(key=lambda x: -(x["unemployment_pct"] or 0))
    return out[:limit]


# ── Tier B — regional drilldowns ────────────────────────────────────────

async def _by_geography(product_id: int, geography_ids: dict[int, str],
                        coord_template: str, value_key: str, sort_desc: bool = True) -> list[dict]:
    """Fetch a single metric across many geographies; match by coordinate."""
    coord_to_name = {coord_template.format(geo_id=gid): name for gid, name in geography_ids.items()}
    queries = [{"productId": product_id, "coordinate": c, "latestN": 1} for c in coord_to_name]
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods", queries)
    out = []
    for entry in d:
        o = entry.get("object", {})
        name = coord_to_name.get(o.get("coordinate", ""))
        pts = o.get("vectorDataPoint") or []
        if name and pts and pts[-1].get("value") is not None:
            out.append({"geography": name, value_key: pts[-1].get("value"),
                        "period": pts[-1].get("refPer")})
    return sorted(out, key=lambda x: -(x[value_key] or 0)) if sort_desc else out


@safe_tool
async def get_gdp_by_province() -> list[dict]:
    """Annual provincial GDP at market prices, current dollars ($M), latest year.

    Table 36-10-0222 expenditure-based. Territories included (13 geographies).
    """
    provinces = {
        2: "Newfoundland and Labrador", 3: "Prince Edward Island",
        4: "Nova Scotia",               5: "New Brunswick",
        6: "Quebec",                    7: "Ontario",
        8: "Manitoba",                  9: "Saskatchewan",
        10: "Alberta",                  11: "British Columbia",
        12: "Yukon",                    13: "Northwest Territories",
        14: "Nunavut",
    }
    return await _by_geography(36100222, provinces,
                                "{geo_id}.2.38.0.0.0.0.0.0.0",
                                "gdp_current_prices_m")


@safe_tool
async def get_population_by_province() -> list[dict]:
    """Latest quarterly population estimate per province + territory.

    Table 17-10-0009.
    """
    provinces = {
        2: "Newfoundland and Labrador", 3: "Prince Edward Island",
        4: "Nova Scotia",               5: "New Brunswick",
        6: "Quebec",                    7: "Ontario",
        8: "Manitoba",                  9: "Saskatchewan",
        10: "Alberta",                  11: "British Columbia",
        12: "Yukon",                    13: "Northwest Territories",
        14: "Nunavut",
    }
    return await _by_geography(17100009, provinces,
                                "{geo_id}.0.0.0.0.0.0.0.0.0",
                                "population")


@safe_tool
async def get_interprovincial_migration() -> list[dict]:
    """Latest quarterly interprovincial migration — net inflow per province.

    Positive = more people moving IN than OUT. Table 17-10-0020.
    """
    provinces = {
        2: "Newfoundland and Labrador", 3: "Prince Edward Island",
        4: "Nova Scotia",               5: "New Brunswick",
        6: "Quebec",                    7: "Ontario",
        8: "Manitoba",                  9: "Saskatchewan",
        10: "Alberta",                  11: "British Columbia",
        12: "Yukon",                    13: "Northwest Territories",
        14: "Nunavut",
    }
    # Get in-migrants (coord X.1) and out-migrants (coord X.2)
    in_coord_to_name = {f"{gid}.1.0.0.0.0.0.0.0.0": name for gid, name in provinces.items()}
    out_coord_to_name = {f"{gid}.2.0.0.0.0.0.0.0.0": name for gid, name in provinces.items()}
    queries = ([{"productId": 17100020, "coordinate": c, "latestN": 1} for c in in_coord_to_name] +
               [{"productId": 17100020, "coordinate": c, "latestN": 1} for c in out_coord_to_name])
    d = await _post("/getDataFromCubePidCoordAndLatestNPeriods", queries)
    ins: dict[str, float] = {}
    outs: dict[str, float] = {}
    period = None
    for entry in d:
        o = entry.get("object", {})
        c = o.get("coordinate", "")
        pts = o.get("vectorDataPoint") or []
        if not pts:
            continue
        val, per = pts[-1].get("value"), pts[-1].get("refPer")
        period = period or per
        if c in in_coord_to_name:
            ins[in_coord_to_name[c]] = val
        elif c in out_coord_to_name:
            outs[out_coord_to_name[c]] = val
    out = []
    for name in provinces.values():
        if name in ins and name in outs:
            net = (ins[name] or 0) - (outs[name] or 0)
            out.append({"province": name, "in_migrants": ins[name],
                        "out_migrants": outs[name], "net_migration": net,
                        "period": period})
    return sorted(out, key=lambda x: -x["net_migration"])


@safe_tool
async def get_unemployment_by_cma(limit: int = 20) -> list[dict]:
    """LFS unemployment rate by CMA (Census Metropolitan Area), ranked.

    Table 14-10-0459 (3-month moving average, SA). Cities like Halifax,
    Toronto, Vancouver, Ottawa, Montréal.
    """
    md = await _post("/getCubeMetadata", [{"productId": 14100459}])
    geos = [(m["memberId"], m["memberNameEn"])
            for dim in md[0]["object"]["dimension"]
            if dim["dimensionPositionId"] == 1
            for m in dim["member"]]
    # Filter to CMAs (they contain a comma with province name)
    cmas = {gid: name for gid, name in geos if "," in name}
    # coord: geo, unemp rate (5), estimate (1), SA (1)
    coord_to_name = {f"{gid}.5.1.1.0.0.0.0.0.0": name for gid, name in cmas.items()}
    queries = [{"productId": 14100459, "coordinate": c, "latestN": 1} for c in coord_to_name]
    # Chunk to be safe
    all_results = []
    for i in range(0, len(queries), 25):
        chunk = queries[i:i+25]
        d = await _post("/getDataFromCubePidCoordAndLatestNPeriods", chunk)
        for entry in d:
            o = entry.get("object", {})
            name = coord_to_name.get(o.get("coordinate", ""))
            pts = o.get("vectorDataPoint") or []
            if name and pts and pts[-1].get("value") is not None:
                all_results.append({"cma": name, "unemployment_pct": pts[-1].get("value"),
                                    "period": pts[-1].get("refPer")})
    all_results.sort(key=lambda x: -(x["unemployment_pct"] or 0))
    return all_results[:limit]


# ── Tier C — social + policy indicators ────────────────────────────────

@safe_tool
async def get_crime_severity_by_province() -> list[dict]:
    """Crime Severity Index (CSI) by province + territory, latest annual.

    Table 35-10-0026 (police-reported). Higher CSI = more serious crime.
    Weighted by seriousness of offence, not just count.
    """
    provinces = {
        2: "Newfoundland and Labrador", 4: "Prince Edward Island",
        5: "Nova Scotia",              7: "New Brunswick",
        9: "Quebec",                   16: "Ontario",
        28: "Manitoba",                30: "Saskatchewan",
        33: "Alberta",                 36: "British Columbia",
        40: "Yukon",                   41: "Northwest Territories",
        42: "Nunavut",
    }
    return await _by_geography(35100026, provinces,
                                "{geo_id}.1.0.0.0.0.0.0.0.0",
                                "crime_severity_index")


@safe_tool
async def get_life_expectancy_by_province() -> list[dict]:
    """Life expectancy at birth (both sexes), 3-year estimate, by province.

    Table 13-10-0114 (complete life table). PEI is not published in this
    table (small sample). Territories not published either.
    """
    provinces = {
        1: "Canada",                    2: "Newfoundland and Labrador",
        3: "Nova Scotia",               4: "New Brunswick",
        5: "Quebec",                    6: "Ontario",
        7: "Manitoba",                  8: "Saskatchewan",
        9: "Alberta",                  10: "British Columbia",
    }
    # coord: geo, age=1 (0 years=at birth), sex=1 (both), element=8 (life expectancy)
    return await _by_geography(13100114, provinces,
                                "{geo_id}.1.1.8.0.0.0.0.0.0",
                                "life_expectancy_years")


@safe_tool
async def get_gini_coefficient_by_province() -> list[dict]:
    """Income inequality Gini coefficient (after-tax adjusted), by province, latest.

    Table 11-10-0134. Range 0 (perfect equality) to 1 (perfect inequality).
    Values around 0.30 are typical for developed economies.
    """
    provinces = {
        1: "Canada",                    3: "Newfoundland and Labrador",
        4: "Prince Edward Island",      5: "Nova Scotia",
        6: "New Brunswick",             7: "Quebec",
        8: "Ontario",                   9: "Manitoba",
        10: "Saskatchewan",            11: "Alberta",
        12: "British Columbia",
    }
    return await _by_geography(11100134, provinces,
                                "{geo_id}.3.0.0.0.0.0.0.0.0",
                                "gini_after_tax", sort_desc=True)


@safe_tool
async def get_ghg_emissions_by_province() -> list[dict]:
    """Annual greenhouse gas emissions (kilotonnes CO2eq) by province, total.

    Table 38-10-0097 physical flow account. Total industries + households.
    """
    provinces = {
        1: "Canada",                    2: "Newfoundland and Labrador",
        3: "Prince Edward Island",      4: "Nova Scotia",
        5: "New Brunswick",             6: "Quebec",
        7: "Ontario",                   8: "Manitoba",
        9: "Saskatchewan",             10: "Alberta",
        11: "British Columbia",        12: "Yukon",
        13: "Northwest Territories",   14: "Nunavut",
    }
    return await _by_geography(38100097, provinces,
                                "{geo_id}.1.0.0.0.0.0.0.0.0",
                                "ghg_kt_co2eq")


@safe_tool
async def get_immigration_by_province() -> list[dict]:
    """Quarterly immigrant admissions by province + territory.

    Table 17-10-0040 (components of international migration). Positive
    number = permanent residents admitted that quarter.
    """
    provinces = {
        2: "Newfoundland and Labrador", 3: "Prince Edward Island",
        4: "Nova Scotia",              5: "New Brunswick",
        6: "Quebec",                   7: "Ontario",
        8: "Manitoba",                 9: "Saskatchewan",
        10: "Alberta",                11: "British Columbia",
        12: "Yukon",                  13: "Northwest Territories",
        14: "Nunavut",
    }
    return await _by_geography(17100040, provinces,
                                "{geo_id}.1.0.0.0.0.0.0.0.0",
                                "immigrants")


@safe_tool
async def get_top_causes_of_death(limit: int = 15) -> list[dict]:
    """Top causes of death in Canada (all ages, both sexes), latest year.

    Table 13-10-0394. Number of deaths per cause. Includes cardiovascular,
    cancer, respiratory, etc. Ranked most-to-least deaths.
    """
    md = await _post("/getCubeMetadata", [{"productId": 13100394}])
    causes = [(m["memberId"], m["memberNameEn"])
              for dim in md[0]["object"]["dimension"]
              if dim["dimensionPositionId"] == 4
              for m in dim["member"]
              if m["memberId"] != 100]  # skip "Total, all causes"
    # coord: Canada(1), all ages(1), both sexes(1), cause=cid, number of deaths(2)
    coord_to_name = {f"1.1.1.{cid}.2.0.0.0.0.0": name for cid, name in causes}
    results: list[dict] = []
    # Chunk to avoid API issues
    items = list(coord_to_name.items())
    for i in range(0, len(items), 20):
        chunk = items[i:i+20]
        queries = [{"productId": 13100394, "coordinate": c, "latestN": 1} for c, _ in chunk]
        try:
            d = await _post("/getDataFromCubePidCoordAndLatestNPeriods", queries)
        except Exception:
            continue
        for entry in d:
            o = entry.get("object", {})
            c = o.get("coordinate", "")
            pts = o.get("vectorDataPoint") or []
            if pts and c in coord_to_name and pts[-1].get("value") is not None:
                results.append({
                    "cause": coord_to_name[c],
                    "deaths": int(pts[-1]["value"]),
                    "period": pts[-1].get("refPer"),
                })
    results.sort(key=lambda x: -x["deaths"])
    return results[:limit]


@safe_tool
async def get_poverty_rate_by_province() -> list[dict]:
    """Poverty rate (% below Market Basket Measure) by province, latest annual.

    Table 11-10-0093 with MBM 2023 base — Canada's official poverty measure.
    """
    provinces = {
        1: "Canada",                    3: "Newfoundland and Labrador",
        4: "Prince Edward Island",      5: "Nova Scotia",
        6: "New Brunswick",             7: "Quebec",
        8: "Ontario",                   9: "Manitoba",
        10: "Saskatchewan",            11: "Alberta",
        12: "British Columbia",
    }
    # coord: geo, all persons (1), MBM 2023 base (3), percentage (2)
    return await _by_geography(11100093, provinces,
                                "{geo_id}.1.3.2.0.0.0.0.0.0",
                                "poverty_rate_pct")


if __name__ == "__main__":
    mcp.run()
