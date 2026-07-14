"""Canadian federal weather + water MCP — ECCC + DFO/CHS.

Wraps two federal APIs, both no-auth:
- api.weather.gc.ca (MSC GeoMet) — weather, alerts, air quality, hydrometric
- api-iwls.dfo-mpo.gc.ca (Canadian Hydrographic Service) — tides + water levels

Collections used from MSC GeoMet:
- citypageweather-realtime
- weather-alerts
- aqhi-stations / aqhi-observations-realtime
- swob-stations / swob-realtime
- hydrometric-stations / hydrometric-realtime
- climate-stations / climate-daily / climate-hourly / climate-normals
- marineweather-realtime
"""

from __future__ import annotations

import functools
import inspect

import httpx
from mcp.server.fastmcp import FastMCP

API = "https://api.weather.gc.ca/collections"
TIMEOUT = 15.0
UA = {"User-Agent": "eccc-weather-mcp/0.2 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("eccc-weather")


def safe_tool(_fn=None, /):
    """Decorator: register with MCP AND turn any exception into a structured error.

    Applied uniformly to every tool. Guarantees the tool never crashes the
    server — worst case it returns {"error": "..."} that the caller can
    surface. Handles httpx timeout / HTTP status / connection errors +
    generic Python exceptions, all with short human-readable messages.
    """
    def _wrap(fn):
        return_list = str(inspect.signature(fn).return_annotation).endswith("[dict]")

        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            try:
                return await fn(*args, **kwargs)
            except httpx.TimeoutException as e:
                err = f"upstream timeout after {TIMEOUT}s ({type(e).__name__})"
            except httpx.HTTPStatusError as e:
                err = f"upstream HTTP {e.response.status_code} — {e.response.reason_phrase or 'unknown'}"
            except httpx.RequestError as e:
                err = f"network error: {type(e).__name__}: {e}"[:200]
            except (ValueError, KeyError, TypeError) as e:
                err = f"bad input or unexpected response shape: {type(e).__name__}: {e}"[:200]
            except Exception as e:
                err = f"internal: {type(e).__name__}: {e}"[:200]
            return [{"error": err}] if return_list else {"error": err}

        return mcp.tool()(wrapper)
    return _wrap(_fn) if _fn is not None else _wrap


def _en(node, *keys):
    """Walk nested dict, pull .en at leaf."""
    cur = node
    for k in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    if isinstance(cur, dict) and "en" in cur:
        return cur["en"]
    return cur


async def _fetch_city(city_id: str) -> dict | None:
    """Get the full citypage feature for a city."""
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/citypageweather-realtime/items",
                        params={"identifier": city_id, "f": "json"})
        r.raise_for_status()
    feats = r.json().get("features", [])
    return feats[0].get("properties") if feats else None


# ── Discovery ────────────────────────────────────────────────────────────

@safe_tool
async def find_city(query: str, limit: int = 10) -> list[dict]:
    """Search ECCC citypage weather sites by name substring (case-insensitive).

    Returns identifiers to feed into the other tools.
    """
    q = query.strip().lower()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/citypageweather-realtime/items",
                        params={"f": "json", "limit": 2000})
        r.raise_for_status()
    hits = []
    for feat in r.json().get("features", []):
        p = feat["properties"]
        name = (_en(p, "name") or "")
        if q in name.lower():
            ident = p.get("identifier", "")
            hits.append({
                "identifier": ident,
                "name": name,
                "region": _en(p, "region"),
                "province": ident.split("-", 1)[0].upper() if "-" in ident else None,
            })
            if len(hits) >= limit:
                break
    return hits


# ── Current + short-range from citypage ──────────────────────────────────

@safe_tool
async def get_current_weather(city_id: str) -> dict:
    """Current conditions for a Canadian city.

    city_id: identifier like 'qc-133' from find_city.
    """
    p = await _fetch_city(city_id)
    if not p:
        return {"error": f"no city found for '{city_id}'"}
    cc = p.get("currentConditions") or {}
    return {
        "city": _en(p, "name"),
        "region": _en(p, "region"),
        "temperature_c": _en(cc, "temperature", "value"),
        "condition": _en(cc, "condition"),
        "wind_speed_kmh": _en(cc, "wind", "speed", "value"),
        "wind_gust_kmh": _en(cc, "wind", "gust", "value"),
        "wind_direction": _en(cc, "wind", "direction", "value"),
        "humidity_pct": _en(cc, "relativeHumidity", "value"),
        "dewpoint_c": _en(cc, "dewpoint", "value"),
        "pressure_kpa": _en(cc, "pressure", "value"),
        "last_updated": p.get("lastUpdated"),
    }


@safe_tool
async def get_forecast(city_id: str, days: int = 5) -> list[dict]:
    """Multi-day forecast for a Canadian city.

    Each period is roughly half a day (Tonight, Monday, Monday night, …).
    """
    p = await _fetch_city(city_id)
    if not p:
        return [{"error": f"no city found for '{city_id}'"}]
    fg = p.get("forecastGroup") or {}
    out = []
    for f in (fg.get("forecasts") or [])[: days * 2]:
        out.append({
            "period": _en(f, "period", "textForecastName"),
            "summary": _en(f, "textSummary"),
            "temperature_c": _en(f, "temperatures", "temperature", 0, "value") if False else None,
            # temperatures.temperature is a list; grab first entry if present
            "temperature_summary": _en(f, "temperatures", "textSummary"),
            "wind_summary": _en(f, "winds", "textSummary"),
            "pop_pct": _en(f, "abbreviatedForecast", "pop", "value"),
        })
    return out


@safe_tool
async def get_hourly_forecast(city_id: str, hours: int = 24) -> list[dict]:
    """Hour-by-hour forecast for a Canadian city (up to 24h ahead)."""
    p = await _fetch_city(city_id)
    if not p:
        return [{"error": f"no city found for '{city_id}'"}]
    hfg = p.get("hourlyForecastGroup") or {}
    out = []
    for h in (hfg.get("hourlyForecasts") or [])[:hours]:
        out.append({
            "time": h.get("timestamp"),
            "condition": _en(h, "condition"),
            "temperature_c": _en(h, "temperature", "value"),
            "wind_speed_kmh": _en(h, "wind", "speed", "value"),
            "wind_direction": _en(h, "wind", "direction", "value"),
            "pop_pct": _en(h, "lop", "value"),
        })
    return out


@safe_tool
async def get_riseset(city_id: str) -> dict:
    """Sunrise / sunset today for a Canadian city."""
    p = await _fetch_city(city_id)
    if not p:
        return {"error": f"no city found for '{city_id}'"}
    return p.get("riseSet") or {}


@safe_tool
async def get_city_warnings(city_id: str) -> dict:
    """Active weather warnings/watches/advisories for a specific city."""
    p = await _fetch_city(city_id)
    if not p:
        return {"error": f"no city found for '{city_id}'"}
    return p.get("warnings") or {"events": [], "note": "no active warnings"}


# ── Nation-wide alerts ───────────────────────────────────────────────────

@safe_tool
async def list_active_alerts(province: str | None = None, limit: int = 20) -> list[dict]:
    """List currently-active weather alerts across Canada.

    province: optional 2-letter code (AB, BC, MB, NB, NL, NS, NT, NU, ON, PE, QC, SK, YT).
    """
    params = {"f": "json", "limit": limit}
    if province:
        params["province"] = province.upper()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/weather-alerts/items", params=params)
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        out.append({
            "area": a.get("feature_name_en"),
            "province": a.get("province"),
            "type": a.get("alert_type"),
            "name": a.get("alert_name_en"),
            "published": a.get("publication_datetime"),
            "expires": a.get("expiration_datetime"),
            "impact": a.get("impact_en"),
            "text": (a.get("alert_text_en") or "")[:600],
        })
    return out


# ── Air Quality ──────────────────────────────────────────────────────────

@safe_tool
async def get_air_quality_near(lat: float, lon: float, radius_km: float = 50) -> list[dict]:
    """Nearest Air Quality Health Index (AQHI) observations to a lat/lon.

    Returns up to 5 nearby stations sorted by distance, with the latest reading.
    """
    # bbox approx: 1 deg ~= 111 km
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(0.1, abs(lat) / 90.0)) if lat != 0 else radius_km / 111.0
    bbox = f"{lon - dlon},{lat - dlat},{lon + dlon},{lat + dlat}"
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/aqhi-observations-realtime/items",
                        params={"f": "json", "bbox": bbox, "limit": 20, "latest": "true"})
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        out.append({
            "location": a.get("location_name_en"),
            "location_id": a.get("location_id"),
            "aqhi": a.get("aqhi"),
            "observed_at": a.get("observation_datetime_text_en"),
        })
    return out[:5]


# ── Hydrometric (rivers) ─────────────────────────────────────────────────

@safe_tool
async def find_hydro_station(query: str, province: str | None = None, limit: int = 10) -> list[dict]:
    """Search real-time hydrometric (river) monitoring stations by name.

    query: case-insensitive substring of station name (e.g. 'St. Lawrence').
    province: optional 2-letter code to narrow results.
    """
    q = query.strip().lower()
    params = {"f": "json", "limit": 500}
    if province:
        params["PROV_TERR_STATE_LOC"] = province.upper()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/hydrometric-stations/items", params=params)
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        name = (a.get("STATION_NAME") or "")
        if q in name.lower():
            out.append({
                "station_number": a.get("STATION_NUMBER"),
                "name": name,
                "province": a.get("PROV_TERR_STATE_LOC"),
                "status": a.get("STATUS_EN"),
            })
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_river_level(station_number: str, hours: int = 24) -> list[dict]:
    """Recent water level + discharge readings for a hydrometric station.

    station_number: e.g. '02OA054' from find_hydro_station.
    hours: how many hours of readings to fetch (default 24).
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/hydrometric-realtime/items",
                        params={"f": "json", "STATION_NUMBER": station_number,
                                "sortby": "-DATETIME", "limit": hours})
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        out.append({
            "time": a.get("DATETIME"),
            "level_m": a.get("LEVEL"),
            "discharge_cms": a.get("DISCHARGE"),
            "station_name": a.get("STATION_NAME"),
        })
    return out


# ── Marine ───────────────────────────────────────────────────────────────

@safe_tool
async def find_marine_area(query: str, limit: int = 10) -> list[dict]:
    """Search marine forecast areas by name (e.g. 'Fundy', 'Gulf', 'St. Lawrence').

    Canada has ~200 marine forecast zones — Great Lakes, coasts, rivers.
    Use the returned area name as input to get_marine_forecast.
    """
    q = query.strip().lower()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/marineweather-realtime/items",
                        params={"f": "json", "limit": 300})
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"].get("area") or {}
        name = _en(a, "value") or ""
        if q in name.lower():
            out.append({
                "area": name,
                "region": _en(a, "region"),
                "sub_region": _en(a, "subRegion"),
            })
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_marine_forecast(area_query: str) -> dict:
    """Marine forecast + warnings for the marine area whose name matches.

    Returns warnings, regular forecast periods, and extended forecast.
    """
    q = area_query.strip().lower()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/marineweather-realtime/items",
                        params={"f": "json", "limit": 300})
        r.raise_for_status()
    for feat in r.json().get("features", []):
        p = feat["properties"]
        name = _en(p.get("area") or {}, "value") or ""
        if q in name.lower():
            warnings_out = []
            for loc in (p.get("warnings") or {}).get("locations", []) or []:
                for ev in loc.get("events", []) or []:
                    warnings_out.append({
                        "location": _en(loc, "name"),
                        "event": _en(ev, "name"),
                        "type": _en(ev, "type"),
                        "status": _en(ev, "status"),
                    })
            regular = []
            for loc in (p.get("regularForecast") or {}).get("locations", []) or []:
                for period in loc.get("weatherConditions", []) or []:
                    regular.append({
                        "period": _en(period, "name"),
                        "conditions": _en(period, "conditions"),
                    })
            return {
                "area": name,
                "region": _en(p.get("area") or {}, "region"),
                "last_updated": p.get("lastUpdated"),
                "warnings": warnings_out,
                "regular_forecast": regular[:8],
            }
    return {"error": f"no marine area matched '{area_query}'"}


# ── Climate history + normals ────────────────────────────────────────────

@safe_tool
async def find_climate_station(query: str, province: str | None = None, limit: int = 10) -> list[dict]:
    """Search ECCC climate stations by name.

    Returns CLIMATE_IDENTIFIER (use for climate-daily / climate-normals) plus
    which datasets are available (normals, hourly, daily ranges).
    """
    q = query.strip().upper()
    params = {"f": "json", "limit": 100, "STATION_NAME": q}
    if province:
        params["PROV_STATE_TERR_CODE"] = province.upper()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/climate-stations/items", params=params)
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        out.append({
            "station_name": a.get("STATION_NAME"),
            "climate_id": a.get("CLIMATE_IDENTIFIER"),
            "stn_id": a.get("STN_ID"),
            "province": a.get("PROV_STATE_TERR_CODE"),
            "has_normals": a.get("HAS_NORMALS_DATA") == "Y",
            "daily_from": (a.get("DLY_FIRST_DATE") or "")[:10] or None,
            "daily_to": (a.get("DLY_LAST_DATE") or "")[:10] or None,
            "hourly_from": (a.get("HLY_FIRST_DATE") or "")[:10] or None,
            "hourly_to": (a.get("HLY_LAST_DATE") or "")[:10] or None,
        })
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_climate_daily(climate_id: str, start_date: str, end_date: str | None = None) -> list[dict]:
    """Historical daily observations for a climate station.

    climate_id: from find_climate_station (e.g. '7051200').
    start_date: 'YYYY-MM-DD'.
    end_date: 'YYYY-MM-DD' inclusive; if omitted, defaults to start_date (single day).

    Returns per-day max/min/mean temp, total precip, snow, heating/cooling degree days.
    """
    end_date = end_date or start_date
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/climate-daily/items", params={
            "f": "json",
            "CLIMATE_IDENTIFIER": climate_id,
            "datetime": f"{start_date}/{end_date}",
            "limit": 400,
            "sortby": "LOCAL_DATE",
        })
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        out.append({
            "date": (a.get("LOCAL_DATE") or "")[:10],
            "max_temp_c": a.get("MAX_TEMPERATURE"),
            "min_temp_c": a.get("MIN_TEMPERATURE"),
            "mean_temp_c": a.get("MEAN_TEMPERATURE"),
            "total_precip_mm": a.get("TOTAL_PRECIPITATION"),
            "total_rain_mm": a.get("TOTAL_RAIN"),
            "total_snow_cm": a.get("TOTAL_SNOW"),
            "snow_on_ground_cm": a.get("SNOW_ON_GROUND"),
            "heating_dd": a.get("HEATING_DEGREE_DAYS"),
            "cooling_dd": a.get("COOLING_DEGREE_DAYS"),
        })
    return out


@safe_tool
async def get_climate_normals(climate_id: str, month: int) -> list[dict]:
    """30-year climate normals (1981-2010) for a given month at a station.

    Returns every measured element (mean temp, max temp, precipitation,
    days with snowfall, etc.) with its value. `has_normals` must be True
    for that station — see find_climate_station.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/climate-normals/items", params={
            "f": "json",
            "CLIMATE_IDENTIFIER": climate_id,
            "MONTH": month,
            "limit": 200,
        })
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        out.append({
            "element": a.get("E_NORMAL_ELEMENT_NAME"),
            "value": a.get("VALUE"),
            "station": a.get("STATION_NAME"),
            "period": f"{a.get('PERIOD_BEGIN')}-{a.get('PERIOD_END')}",
        })
    return out


# ── SWOB — real-time individual station observations ────────────────────

PROV_FULL = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba",
    "NB": "New Brunswick", "NL": "Newfoundland and Labrador",
    "NS": "Nova Scotia", "NT": "Northwest Territories",
    "NU": "Nunavut", "ON": "Ontario", "PE": "Prince Edward Island",
    "QC": "Quebec", "SK": "Saskatchewan", "YT": "Yukon",
}


@safe_tool
async def find_swob_station(query: str, province: str | None = None, limit: int = 10) -> list[dict]:
    """Search SWOB (real-time surface observation) stations by name.

    ~930 automated stations reporting every minute nationwide.
    province: 2-letter code (QC, BC, ON…) — mapped to the full name upstream.
    """
    q = query.strip().lower()
    params = {"f": "json", "limit": 200}
    if province:
        params["province_territory"] = PROV_FULL.get(province.upper(), province)
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/swob-stations/items", params=params)
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        name = (a.get("name") or "")
        if q in name.lower():
            out.append({
                "name": name,
                "msc_id": a.get("msc_id"),
                "wmo_id": a.get("wmo_id"),
                "iata_id": a.get("iata_id"),
                "province": a.get("province_territory"),
                "auto_or_manned": a.get("auto_man"),
            })
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_swob_observation(msc_id: str) -> dict:
    """Latest real-time SWOB observation for a station.

    msc_id: from find_swob_station. Returns air temp, humidity, pressure,
    dewpoint, wind, precipitation past hour, and station name/time.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/swob-realtime/items", params={
            "f": "json",
            "msc_id-value": msc_id,
            "sortby": "-obs_date_tm",
            "limit": 1,
        })
        r.raise_for_status()
    feats = r.json().get("features", [])
    if not feats:
        return {"error": f"no observation for msc_id '{msc_id}'"}
    a = feats[0]["properties"]
    return {
        "station": a.get("stn_nam-value"),
        "msc_id": a.get("msc_id-value"),
        "observed_at": a.get("obs_date_tm"),
        "air_temp_c": a.get("air_temp"),
        "dewpoint_c": a.get("dwpt_temp"),
        "humidity_pct": a.get("rel_hum"),
        "pressure_hpa": a.get("stn_pres"),
        "precip_mm_past_1hr": a.get("pcpn_amt_pst1hr"),
        "snow_depth_cm": a.get("snw_dpth"),
        "wetbulb_c": a.get("wetblb_temp"),
    }


# ── Historical hourly climate ────────────────────────────────────────────

@safe_tool
async def get_climate_hourly(climate_id: str, start_datetime: str, end_datetime: str) -> list[dict]:
    """Historical hourly observations for a climate station.

    climate_id: from find_climate_station (must have hourly_from populated).
    start_datetime / end_datetime: 'YYYY-MM-DD HH:MM' or 'YYYY-MM-DD' (whole day).

    Returns per-hour temperature, dewpoint, humidity, wind, pressure, visibility,
    and text weather description (e.g. 'Rain', 'Clear').
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/climate-hourly/items", params={
            "f": "json",
            "CLIMATE_IDENTIFIER": climate_id,
            "datetime": f"{start_datetime}/{end_datetime}",
            "sortby": "LOCAL_DATE",
            "limit": 500,
        })
        r.raise_for_status()
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        out.append({
            "local_time": (a.get("LOCAL_DATE") or "")[:16],
            "temp_c": a.get("TEMP"),
            "dewpoint_c": a.get("DEW_POINT_TEMP"),
            "humidity_pct": a.get("RELATIVE_HUMIDITY"),
            "wind_speed_kmh": a.get("WIND_SPEED"),
            "wind_direction_deg": a.get("WIND_DIRECTION"),
            "pressure_kpa": a.get("STATION_PRESSURE"),
            "visibility_km": a.get("VISIBILITY"),
            "weather": a.get("WEATHER_ENG_DESC"),
            "humidex": a.get("HUMIDEX"),
            "windchill": a.get("WINDCHILL"),
        })
    return out


# ── UV index ──────────────────────────────────────────────────────────────

@safe_tool
async def get_uv_forecast(city_id: str) -> list[dict]:
    """UV index forecast for the upcoming daytime periods.

    Not every period has UV — night periods return null. Categories are
    typically low / moderate / high / very high / extreme.
    """
    p = await _fetch_city(city_id)
    if not p:
        return [{"error": f"no city found for '{city_id}'"}]
    out = []
    for f in (p.get("forecastGroup") or {}).get("forecasts", []):
        uv = f.get("uv")
        if uv:
            out.append({
                "period": _en(f, "period", "textForecastName"),
                "uv_index": _en(uv, "index"),
                "category": _en(uv, "category"),
                "summary": _en(uv, "textSummary"),
            })
    return out


# ── Tides + water levels (Canadian Hydrographic Service via IWLS) ────────

IWLS = "https://api-iwls.dfo-mpo.gc.ca/api/v1"


async def _iwls_station_by_code(code: str) -> dict | None:
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{IWLS}/stations", params={"code": code})
        r.raise_for_status()
    hits = r.json() or []
    return hits[0] if hits else None


@safe_tool
async def find_tide_station(query: str, limit: int = 10) -> list[dict]:
    """Search Canadian Hydrographic Service tide + water-level stations.

    1,572 stations along all coasts, the St. Lawrence, and Great Lakes.
    Returns the 5-digit CHS `code` to use with the other tide tools.
    """
    q = query.strip().lower()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{IWLS}/stations")
        r.raise_for_status()
    out = []
    for s in r.json():
        name = (s.get("officialName") or "")
        alt = (s.get("alternativeName") or "")
        if q in name.lower() or q in alt.lower():
            out.append({
                "code": s.get("code"),
                "name": name,
                "alternative_name": alt or None,
                "latitude": s.get("latitude"),
                "longitude": s.get("longitude"),
                "operating": s.get("operating"),
            })
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_tide_predictions(station_code: str, days: int = 2) -> list[dict]:
    """High and low tide predictions for a CHS station.

    station_code: 5-digit CHS code from find_tide_station (e.g. '02985' Rimouski).
    days: how far ahead to predict (default 2, max ~30).

    Predictions available for BOTH operating and non-operating stations
    (they're astronomical, computed from historical data + tide constants).
    """
    from datetime import datetime, timezone, timedelta
    st = await _iwls_station_by_code(station_code)
    if not st:
        return [{"error": f"no station for code '{station_code}'"}]
    # Find the wlp-hilo timeseries
    ts = [t for t in st.get("timeSeries", []) if t.get("code") == "wlp-hilo"]
    if not ts:
        return [{"error": f"station {station_code} has no tide predictions"}]
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{IWLS}/stations/{st['id']}/data", params={
            "time-series-code": "wlp-hilo",
            "from": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to":   end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        r.raise_for_status()
    events = r.json() or []
    # Tag high/low by comparing consecutive values
    out = []
    for i, e in enumerate(events):
        prev = events[i - 1]["value"] if i > 0 else None
        nxt = events[i + 1]["value"] if i < len(events) - 1 else None
        higher_than_prev = prev is None or e["value"] > prev
        higher_than_next = nxt is None or e["value"] > nxt
        kind = "high" if higher_than_prev and higher_than_next else "low"
        out.append({
            "time": e.get("eventDate"),
            "height_m": e.get("value"),
            "kind": kind,
        })
    return out


@safe_tool
async def get_water_level(station_code: str, hours: int = 6) -> list[dict]:
    """Recent measured water level for a CHS station (per-minute readings).

    Only works for `operating=True` stations. Returns the last `hours` of
    observations. Use find_tide_station to check operating status.
    """
    from datetime import datetime, timezone, timedelta
    st = await _iwls_station_by_code(station_code)
    if not st:
        return [{"error": f"no station for code '{station_code}'"}]
    if not st.get("operating"):
        return [{"error": f"station {station_code} ({st.get('officialName')}) is not operating; try get_tide_predictions"}]
    ts = [t for t in st.get("timeSeries", []) if t.get("code") == "wlo"]
    if not ts:
        return [{"error": f"station {station_code} has no water-level observations"}]
    now = datetime.now(timezone.utc)
    start = now - timedelta(hours=hours)
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{IWLS}/stations/{st['id']}/data", params={
            "time-series-code": "wlo",
            "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to":   now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        r.raise_for_status()
    # Return most-recent first
    return [{"time": e.get("eventDate"), "level_m": e.get("value")}
            for e in (r.json() or [])[::-1]]


# ── Weather radar (MSC GeoMet WMS) ───────────────────────────────────────

GEOMET_WMS = "https://geo.weather.gc.ca/geomet"

# Bounding boxes (south, west, north, east) — WGS84
RADAR_REGIONS = {
    "national":     (41, -141, 84, -52),
    "atlantic":     (43, -70, 52, -52),
    "gaspesie":     (47.5, -67, 49.5, -63),
    "quebec":       (45, -80, 62, -57),
    "ontario":      (41, -95, 57, -74),
    "prairies":     (49, -120, 61, -89),
    "bc":           (48, -140, 60, -114),
    "arctic":       (60, -141, 84, -52),
    "great_lakes":  (41, -93, 49, -74),
    "st_lawrence":  (45, -75, 51, -55),
}


@safe_tool
async def get_radar_image_url(
    region: str = "national",
    product: str = "rain",
    city_id: str | None = None,
    width: int = 1024,
    height: int = 768,
) -> dict:
    """Live MSC weather-radar image URL + interactive viewer link.

    region: one of national / atlantic / gaspesie / quebec / ontario /
        prairies / bc / arctic / great_lakes / st_lawrence.
        Ignored if city_id is provided.
    city_id: optional citypage identifier — centres on that city (±2° box).
    product: 'rain' (RADAR_1KM_RRAI, mm/h) or 'snow' (RADAR_1KM_RSNO, cm/h).

    Returns three URLs:
      - image_url:  raw MSC GeoMet WMS PNG (transparent overlay, meant for
                    composing over a basemap in a map client)
      - viewer_url: weather.gc.ca interactive page — has basemap, animation,
                    zoom, colour legend. Use this to render for humans.
      - bbox_s_w_n_e / layer / unit: metadata for downstream tools.
    """
    center_lat = center_lon = None
    if city_id:
        async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
            r = await c.get(f"{API}/citypageweather-realtime/items",
                            params={"identifier": city_id, "f": "json"})
            r.raise_for_status()
        feats = r.json().get("features", [])
        coords = (feats[0].get("geometry") or {}).get("coordinates") if feats else None
        if not coords:
            return {"error": f"no coordinates for city '{city_id}'"}
        center_lon, center_lat = coords[0], coords[1]
        bbox = (center_lat - 2, center_lon - 3, center_lat + 2, center_lon + 3)
        label = f"{_en(feats[0]['properties'],'name')} ±2°"
        viewer_zoom = 8
    else:
        bbox = RADAR_REGIONS.get(region.lower())
        if not bbox:
            return {"error": f"unknown region '{region}'; choose from {sorted(RADAR_REGIONS)}"}
        label = region.lower()
        center_lat = (bbox[0] + bbox[2]) / 2
        center_lon = (bbox[1] + bbox[3]) / 2
        viewer_zoom = {"national": 4, "arctic": 4, "atlantic": 6, "quebec": 5,
                       "ontario": 5, "prairies": 5, "bc": 5, "great_lakes": 5,
                       "st_lawrence": 6, "gaspesie": 8}.get(region.lower(), 5)

    layer = "RADAR_1KM_RSNO" if product.lower() == "snow" else "RADAR_1KM_RRAI"
    unit = "cm/h (snow)" if product.lower() == "snow" else "mm/h (rain)"
    s, w, n, e = bbox
    from urllib.parse import urlencode
    image_url = f"{GEOMET_WMS}?" + urlencode({
        "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
        "LAYERS": layer, "CRS": "EPSG:4326",
        "BBOX": f"{s},{w},{n},{e}",
        "WIDTH": width, "HEIGHT": height,
        "FORMAT": "image/png", "TRANSPARENT": "TRUE",
    })
    viewer_url = ("https://weather.gc.ca/index_e.html?"
                  f"coords={center_lat:.4f},{center_lon:.4f},{viewer_zoom}"
                  "&layers=,radar")
    return {
        "image_url": image_url,
        "viewer_url": viewer_url,
        "region": label,
        "product": product.lower(),
        "unit": unit,
        "layer": layer,
        "bbox_s_w_n_e": list(bbox),
        "note": "image_url is a transparent overlay for map clients. "
                "For a human-friendly render (basemap + animation + legend), use viewer_url.",
    }


# ── Air quality forecasts ────────────────────────────────────────────────

@safe_tool
async def get_air_quality_forecast(location_id: str, hours: int = 24) -> list[dict]:
    """Upcoming AQHI (Air Quality Health Index) forecasts for a location.

    location_id: 5-letter AQHI station code (e.g. 'DADHJ' Moncton).
      Search aqhi-stations via get_air_quality_near to find IDs.
    hours: how many hours ahead to fetch (default 24).
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/aqhi-forecasts-realtime/items", params={
            "f": "json",
            "location_id": location_id,
            "limit": hours,
            "sortby": "forecast_datetime",
        })
        r.raise_for_status()
    return [{
        "location": p["properties"].get("location_name_en"),
        "for_time": p["properties"].get("forecast_datetime"),
        "aqhi": p["properties"].get("aqhi"),
        "published": p["properties"].get("publication_datetime"),
    } for p in r.json().get("features", [])]


# ── Wildfires + fire weather (NRCan CWFIS) ───────────────────────────────

CWFIS_WFS = "https://cwfis.cfs.nrcan.gc.ca/geoserver/public/wfs"


@safe_tool
async def list_hotspots(province: str | None = None, limit: int = 50) -> list[dict]:
    """Satellite-detected wildfire hotspots in the last 24 hours.

    province: optional 2-letter code (QC, BC, AB, ON, NT, YT, NU, MB, SK,
      NB, NS, PE, NL). Note: CWFIS uses 'NF' for Newfoundland.
    limit: max hotspots to return, sorted most recent first.
    """
    params = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
              "typeName": "public:hotspots_last24hrs",
              "outputFormat": "application/json",
              "count": limit}
    if province:
        # CWFIS hotspots are not tagged with province — inform caller
        return [{"note": "CWFIS hotspots are not tagged with province; "
                        "filter downstream by lat/lon if needed."}]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(CWFIS_WFS, params=params)
        r.raise_for_status()
    features = sorted(r.json().get("features", []),
                     key=lambda f: f["properties"].get("rep_date") or "",
                     reverse=True)
    out = []
    for f in features:
        p = f["properties"]
        out.append({
            "reported": p.get("rep_date"),
            "lat": p.get("lat"),
            "lon": p.get("lon"),
            "satellite": p.get("satellite"),
            "sensor": p.get("sensor"),
            "fire_radiative_power_mw": p.get("frp"),
            "estimated_area_ha": p.get("estarea"),
            "fwi": p.get("fwi"),
            "ecozone": p.get("ecozone"),
        })
    return out


@safe_tool
async def find_firewx_station(query: str, province: str | None = None, limit: int = 10) -> list[dict]:
    """Search CWFIS fire-weather stations by name substring.

    ~178 stations reporting Fire Weather Index (FWI) codes daily.
    province: 2-letter code. Note CWFIS uses 'NF' for Newfoundland.
    """
    q = query.strip().upper()
    cql = f"name ILIKE '%{q}%'"
    if province:
        cql += f" AND prov='{province.upper()}'"
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(CWFIS_WFS, params={
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
            "typeName": "public:firewx_stns_current",
            "outputFormat": "application/json",
            "CQL_FILTER": cql,
            "count": limit,
        })
        r.raise_for_status()
    out = []
    for f in r.json().get("features", []):
        p = f["properties"]
        out.append({
            "name": (p.get("name") or "").strip(),
            "wmo_id": p.get("wmo"),
            "aes_id": p.get("aes"),
            "province": (p.get("prov") or "").strip(),
            "lat": p.get("lat"),
            "lon": p.get("lon"),
            "elevation_m": p.get("elev"),
        })
    return out


@safe_tool
async def get_firewx_current(wmo_id: int) -> dict:
    """Current Fire Weather Index conditions at a CWFIS station.

    wmo_id: from find_firewx_station.
    Returns FFMC, DMC, DC, ISI, BUI, FWI, DSR + met conditions.
    Fire Weather Index (FWI) is the headline number: higher = worse.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(CWFIS_WFS, params={
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
            "typeName": "public:firewx_stns_current",
            "outputFormat": "application/json",
            "CQL_FILTER": f"wmo={wmo_id}",
        })
        r.raise_for_status()
    feats = r.json().get("features", [])
    if not feats:
        return {"error": f"no CWFIS station for WMO id {wmo_id}"}
    p = feats[0]["properties"]
    return {
        "station": (p.get("name") or "").strip(),
        "province": (p.get("prov") or "").strip(),
        "observed_at": p.get("rep_date"),
        "temp_c": p.get("temp"),
        "humidity_pct": p.get("rh"),
        "wind_speed_kmh": p.get("ws"),
        "wind_gust_kmh": p.get("wg"),
        "precip_mm": p.get("precip"),
        "ffmc_fine_fuel_moisture": p.get("ffmc"),
        "dmc_duff_moisture": p.get("dmc"),
        "dc_drought_code": p.get("dc"),
        "isi_initial_spread": p.get("isi"),
        "bui_buildup_index": p.get("bui"),
        "fwi_fire_weather_index": p.get("fwi"),
        "dsr_daily_severity_rating": p.get("dsr"),
    }


# ── Long-term climate change trends (AHCCD) ──────────────────────────────

@safe_tool
async def get_ahccd_trends(station_query: str, limit: int = 20) -> list[dict]:
    """Long-term climate trends (adjusted + homogenized) for a station.

    AHCCD = Adjusted and Homogenized Canadian Climate Data. Provides
    scientifically defensible trends in temp, precipitation, snow, rain
    over 50-100+ year periods. Used in IPCC-style climate assessments.

    station_query: substring of station name (e.g. 'MONTREAL', 'TORONTO').
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/ahccd-trends/items", params={
            "f": "json",
            "station_name__nom_station": station_query.upper(),
            "limit": limit,
        })
        r.raise_for_status()
    return [{
        "station": p["properties"].get("station_name__nom_station"),
        "station_id": p["properties"].get("station_id__id_station"),
        "province": p["properties"].get("province__province"),
        "measurement": p["properties"].get("measurement_type__type_mesure"),
        "period": p["properties"].get("period__periode"),
        "trend_value": p["properties"].get("trend_value__valeur_tendance"),
        "year_range": p["properties"].get("year_range__annees"),
        "elevation_m": p["properties"].get("elevation__elevation"),
    } for p in r.json().get("features", [])]


# ── Sea ice, lightning, HRDPS model output (WMS image URLs) ──────────────

def _wms_url(layer: str, bbox, width=1024, height=768) -> str:
    s, w, n, e = bbox
    from urllib.parse import urlencode
    return f"{GEOMET_WMS}?" + urlencode({
        "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
        "LAYERS": layer, "CRS": "EPSG:4326",
        "BBOX": f"{s},{w},{n},{e}",
        "WIDTH": width, "HEIGHT": height,
        "FORMAT": "image/png", "TRANSPARENT": "TRUE",
    })


@safe_tool
async def get_sea_ice_image_url(region: str = "arctic", product: str = "concentration") -> dict:
    """Live sea-ice map image URL.

    region: one of the RADAR_REGIONS presets (arctic best for polar coverage).
    product: 'concentration' (SEA_ICECONC) or 'strength' (SEA_ICESTRENGTH).
    """
    bbox = RADAR_REGIONS.get(region.lower())
    if not bbox:
        return {"error": f"unknown region '{region}'"}
    layer = "SEA_ICESTRENGTH" if product.lower() == "strength" else "SEA_ICECONC"
    return {
        "image_url": _wms_url(layer, bbox),
        "region": region.lower(),
        "product": product.lower(),
        "layer": layer,
        "note": "Canadian Ice Service data via MSC GeoMet WMS. Transparent overlay.",
    }


@safe_tool
async def get_lightning_image_url(region: str = "national") -> dict:
    """Lightning flash density map (flash/km²/min) from MSC.

    Aggregated real-time lightning strikes. Empty overlay = no lightning
    activity in the last observation window.
    """
    bbox = RADAR_REGIONS.get(region.lower())
    if not bbox:
        return {"error": f"unknown region '{region}'"}
    return {
        "image_url": _wms_url("Lightning_2.5km_Density", bbox),
        "region": region.lower(),
        "layer": "Lightning_2.5km_Density",
        "unit": "flash/km²/min",
    }


_HRDPS_LAYERS = {
    "rain_1h":           "HRDPS.CONTINENTAL.DIAG_RN_PT1H",
    "rain_24h":          "HRDPS.CONTINENTAL.DIAG_RN_PT24H",
    "snow_24h":          "HRDPS.CONTINENTAL.DIAG_SN_PT24H",
    "freezing_rain_24h": "HRDPS.CONTINENTAL.DIAG_FR_PT24H",
    "ice_pellets_24h":   "HRDPS.CONTINENTAL.DIAG_PE_PT24H",
    "precip_24h":        "HRDPS.CONTINENTAL.DIAG_PR_PT24H",
    "precip_type":       "HRDPS.CONTINENTAL.DIAG_PTYPE",
}


@safe_tool
async def get_hrdps_forecast_image_url(region: str = "national", product: str = "rain_24h") -> dict:
    """High-resolution numerical forecast image URL (HRDPS model).

    product: rain_1h, rain_24h, snow_24h, freezing_rain_24h,
             ice_pellets_24h, precip_24h, precip_type.
    """
    bbox = RADAR_REGIONS.get(region.lower())
    if not bbox:
        return {"error": f"unknown region '{region}'"}
    layer = _HRDPS_LAYERS.get(product)
    if not layer:
        return {"error": f"unknown product '{product}'; choose from {sorted(_HRDPS_LAYERS)}"}
    return {
        "image_url": _wms_url(layer, bbox),
        "region": region.lower(),
        "product": product,
        "layer": layer,
        "note": "HRDPS = High Resolution Deterministic Prediction System. Latest run.",
    }


# ── Satellite viewer ─────────────────────────────────────────────────────

@safe_tool
async def get_satellite_viewer_url(region: str = "national") -> dict:
    """Link to ECCC's satellite imagery viewer.

    Different satellite composites (visible, infrared, water vapour) with
    animation. Interactive viewer, no direct WMS layer available.
    """
    viewer = {
        "national":  "https://weather.gc.ca/satellite/index_e.html",
        "atlantic":  "https://weather.gc.ca/satellite/satellite_anim_e.html?sat=goes&area=eas",
        "quebec":    "https://weather.gc.ca/satellite/satellite_anim_e.html?sat=goes&area=eas",
        "arctic":    "https://weather.gc.ca/satellite/satellite_anim_e.html?sat=goes&area=nat",
    }.get(region.lower(), "https://weather.gc.ca/satellite/index_e.html")
    return {"viewer_url": viewer, "region": region.lower()}


# ── Space weather (NOAA SWPC — same source Space Weather Canada uses) ────

SWPC = "https://services.swpc.noaa.gov"


@safe_tool
async def get_space_weather_now() -> dict:
    """Current space-weather activity: K index, NOAA scales, solar wind.

    K index measures geomagnetic disturbance (0-9). Higher = stronger
    aurora chance at lower latitudes. NOAA scales R/S/G describe radio
    blackout, solar radiation storm, geomagnetic storm severity.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        k_task = c.get(f"{SWPC}/json/planetary_k_index_1m.json")
        scales_task = c.get(f"{SWPC}/products/noaa-scales.json")
        wind_task = c.get(f"{SWPC}/products/summary/solar-wind-speed.json")
        import asyncio
        k_r, scales_r, wind_r = await asyncio.gather(k_task, scales_task, wind_task)
    k = (k_r.json() or [{}])[-1]
    scales_today = (scales_r.json() or {}).get("0", {})
    wind = (wind_r.json() or [{}])[0]
    return {
        "kp_index": k.get("kp_index"),
        "kp_reported_at": k.get("time_tag"),
        "solar_wind_speed_kms": wind.get("proton_speed"),
        "solar_wind_reported_at": wind.get("time_tag"),
        "current_scales_today": {
            "radio_blackout_R": scales_today.get("R", {}).get("Text"),
            "solar_radiation_S": scales_today.get("S", {}).get("Text"),
            "geomagnetic_storm_G": scales_today.get("G", {}).get("Text"),
        },
    }


@safe_tool
async def get_aurora_probability(lat: float, lon: float) -> dict:
    """Aurora activity probability at a point from NOAA Ovation model.

    Returns aurora value 0-100 for the nearest 1° grid cell to (lat, lon).
    Above ~30 suggests visible activity if skies are clear + it's dark.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{SWPC}/json/ovation_aurora_latest.json")
        r.raise_for_status()
    d = r.json()
    # coordinates: [[lon, lat, value], ...] — grid at 1° resolution, lon 0-359
    lon_norm = int(round(lon % 360))
    lat_norm = int(round(lat))
    val = None
    for entry in d.get("coordinates", []):
        if entry[0] == lon_norm and entry[1] == lat_norm:
            val = entry[2]
            break
    return {
        "lat": lat,
        "lon": lon,
        "aurora_probability": val,
        "observation_time": d.get("Observation Time"),
        "forecast_time": d.get("Forecast Time"),
        "note": "Values 0-100. >30 = potentially visible if dark + clear.",
    }


# ── Extreme weather event archives (ECCC "Top Ten Weather Stories") ─────

@safe_tool
async def get_top10_weather_stories(year: int = 2025) -> list[dict]:
    """Environment Canada's annual "Top 10 Weather Stories" for a given year.

    Curated by David Phillips and the ECCC team. Available years 2017-2025
    (and pre-2017 in different formats). Titles + rank; the source page
    is HTML so this scrapes headings.
    """
    import re
    url = ("https://www.canada.ca/en/environment-climate-change/services/"
           f"top-ten-weather-stories/{year}.html")
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(url)
    if r.status_code != 200:
        return [{"error": f"top-10 not available for {year} (status {r.status_code})"}]
    stories = re.findall(r'<h2[^>]*>\s*(\d+)\.\s+([^<]{5,200})\s*</h2>', r.text)
    return [{"rank": int(rank), "title": title.strip(), "year": year, "source_url": url}
            for rank, title in stories]


# ── Ocean observations (CIOOS Atlantic ERDDAP) ───────────────────────────

CIOOS_ATL = "https://cioosatlantic.ca/erddap"


@safe_tool
async def find_ocean_dataset(query: str, limit: int = 10) -> list[dict]:
    """Search CIOOS Atlantic ERDDAP datasets.

    ~185 datasets covering weather stations, ocean monitoring, buoys,
    marine biology, oceanography, tides + salinity. query is a case-
    insensitive substring matched against dataset id.
    """
    q = query.strip().lower()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{CIOOS_ATL}/tabledap/allDatasets.json")
        r.raise_for_status()
    out = []
    for row in r.json()["table"]["rows"]:
        dsid = row[0]
        if q in dsid.lower():
            out.append({
                "dataset_id": dsid,
                "info_url": f"{CIOOS_ATL}/info/{dsid}/index.html",
                "html_data": f"{CIOOS_ATL}/tabledap/{dsid}.html",
            })
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_ocean_dataset_info(dataset_id: str) -> dict:
    """Metadata for a CIOOS Atlantic dataset: title, institution, variables."""
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{CIOOS_ATL}/info/{dataset_id}/index.json")
        r.raise_for_status()
    info = {"dataset_id": dataset_id, "variables": [],
            "html_data": f"{CIOOS_ATL}/tabledap/{dataset_id}.html"}
    for row in r.json()["table"]["rows"]:
        # row: [Row Type, Variable Name, Attribute Name, Data Type, Value, ...]
        rtype = row[0] if len(row) > 0 else ""
        var = row[1] if len(row) > 1 else ""
        attr = row[2] if len(row) > 2 else ""
        val = row[4] if len(row) > 4 else ""
        if rtype == "attribute" and var == "NC_GLOBAL":
            if attr in ("title", "summary", "institution", "creator_name", "time_coverage_start", "time_coverage_end"):
                info[attr] = val
        elif rtype == "variable":
            info["variables"].append(var)
    return info


# ── Iceberg locations (Canadian Ice Service viewer) ──────────────────────

@safe_tool
async def get_iceberg_chart_url() -> dict:
    """Latest iceberg location chart and analysis pages.

    Canada's Iceberg Analysis Charts + IIP (International Ice Patrol)
    Bulletin cover Grand Banks, Labrador Sea, Baffin Bay. No JSON API,
    but the charts are publicly hosted and update daily.
    """
    return {
        "iceberg_analysis_chart": "https://iceweb1.cis.ec.gc.ca/Prod/page1.xhtml?CanID=11091&lang=en",
        "iceberg_chart_index":    "https://www.canada.ca/en/environment-climate-change/services/ice-forecasts-observations/latest-conditions.html",
        "iip_bulletin":           "https://www.navcen.uscg.gov/international-ice-patrol",
        "note": "Iceberg location is not exposed as a JSON API; these are the "
                "authoritative viewer pages that update daily (CIS) or weekly (IIP).",
    }


# ── Gap-closing tools — parity with Norway + UK ─────────────────────────

@safe_tool
async def get_water_level_forecast(station_code: str, hours: int = 24) -> list[dict]:
    """Water level forecast (astronomical tide + storm surge blended).

    Equivalent to Norway's sea-level-extremes tool. Uses CHS IWLS `wlf`
    time series (Water Level Forecasts generated by the FMS). Operating
    stations only.
    """
    from datetime import datetime, timezone, timedelta
    st = await _iwls_station_by_code(station_code)
    if not st:
        return [{"error": f"no station for code '{station_code}'"}]
    ts = [t for t in st.get("timeSeries", []) if t.get("code") == "wlf"]
    if not ts:
        return [{"error": f"station {station_code} has no water level forecast (wlf) series"}]
    now = datetime.now(timezone.utc)
    end = now + timedelta(hours=hours)
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{IWLS}/stations/{st['id']}/data", params={
            "time-series-code": "wlf",
            "from": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to":   end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        r.raise_for_status()
    return [{"time": e.get("eventDate"), "level_m": e.get("value")}
            for e in (r.json() or [])]


@safe_tool
async def get_water_salinity(station_code: str, hours: int = 24) -> list[dict]:
    """Water salinity readings for a CHS station (if it has the sensor).

    Only some estuary + coastal stations have salinity sensors. Returns
    empty if not available.
    """
    from datetime import datetime, timezone, timedelta
    st = await _iwls_station_by_code(station_code)
    if not st:
        return [{"error": f"no station for code '{station_code}'"}]
    ts = [t for t in st.get("timeSeries", []) if t.get("code") == "ws1"]
    if not ts:
        return [{"error": f"station {station_code} has no salinity (ws1) sensor"}]
    now = datetime.now(timezone.utc)
    start = now - timedelta(hours=hours)
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{IWLS}/stations/{st['id']}/data", params={
            "time-series-code": "ws1",
            "from": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to":   now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
        r.raise_for_status()
    return [{"time": e.get("eventDate"), "salinity_psu": e.get("value")}
            for e in (r.json() or [])[::-1]]


@safe_tool
async def get_aqhi_history(location_id: str, hours: int = 24) -> list[dict]:
    """Hourly AQHI observation history for a station.

    location_id: 5-letter AQHI station code. Returns the last N hourly
    observations, most recent first.
    """
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/aqhi-observations-realtime/items", params={
            "f": "json",
            "location_id": location_id,
            "limit": hours,
            "sortby": "-observation_datetime",
        })
        r.raise_for_status()
    return [{
        "location": p["properties"].get("location_name_en"),
        "time": p["properties"].get("observation_datetime"),
        "aqhi": p["properties"].get("aqhi"),
    } for p in r.json().get("features", [])]


@safe_tool
async def list_flood_warnings(province: str | None = None) -> list[dict]:
    """Currently active flood-related warnings across Canada.

    Filters the weather-alerts collection for water-related alert types
    (river flood, coastal flood, ice jam, storm surge). Equivalent to the
    UK Environment Agency flood warnings tool.
    """
    params = {"f": "json", "limit": 100}
    if province:
        params["province"] = province.upper()
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(f"{API}/weather-alerts/items", params=params)
        r.raise_for_status()
    keywords = ("flood", "high water", "ice jam", "storm surge", "river")
    out = []
    for feat in r.json().get("features", []):
        a = feat["properties"]
        name = (a.get("alert_name_en") or "").lower()
        text = (a.get("alert_text_en") or "").lower()[:500]
        if any(k in name for k in keywords) or any(k in text for k in keywords):
            out.append({
                "area": a.get("feature_name_en"),
                "province": a.get("province"),
                "type": a.get("alert_type"),
                "name": a.get("alert_name_en"),
                "published": a.get("publication_datetime"),
                "expires": a.get("expiration_datetime"),
                "text_excerpt": (a.get("alert_text_en") or "")[:400],
            })
    return out


# ── Grid carbon intensity (Ontario IESO — matches UK's National Grid ESO) ─

IESO_GEN_URL = "http://reports.ieso.ca/public/GenOutputCapability/PUB_GenOutputCapability.xml"

# g CO2eq / kWh — operational emissions per fuel type.
# Source: IPCC AR5 median values + industry defaults for gas peakers.
EMISSION_FACTORS = {
    "NUCLEAR": 0,
    "HYDRO":   0,
    "WIND":    0,
    "SOLAR":   0,
    "GAS":     490,
    "BIOFUEL": 230,
    "COAL":    820,  # Ontario phased out 2014, kept for completeness
}


async def _ieso_ontario_intensity() -> dict:
    import re, xml.etree.ElementTree as ET
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(IESO_GEN_URL)
        r.raise_for_status()
    xml = re.sub(r'\sxmlns="[^"]+"', "", r.text, count=1)
    root = ET.fromstring(xml)
    # Find the latest hour that has any non-zero data (IESO fills the day
    # ahead with forecast, but only past hours are populated with actuals)
    hours_with_data: dict[int, float] = {}
    per_hour: dict[int, dict[str, float]] = {}
    for gen in root.iter("Generator"):
        fuel = (gen.findtext("FuelType") or "").upper()
        outputs = gen.find("Outputs")
        if outputs is None:
            continue
        for out in outputs.findall("Output"):
            try:
                h = int(out.findtext("Hour") or 0)
                mw = float(out.findtext("EnergyMW") or 0)
            except ValueError:
                continue
            if mw > 0:
                hours_with_data[h] = hours_with_data.get(h, 0) + mw
                per_hour.setdefault(h, {})
                per_hour[h][fuel] = per_hour[h].get(fuel, 0) + mw
    if not hours_with_data:
        return {"error": "no generation data available"}
    hour_now = max(hours_with_data)
    fuel_totals = per_hour[hour_now]
    total_mw = sum(fuel_totals.values())
    weighted_g_per_kwh = sum(EMISSION_FACTORS.get(f, 0) * mw for f, mw in fuel_totals.items()) / total_mw
    return {
        "province": "Ontario",
        "source": "IESO Generator Output & Capability report",
        "for_hour_local": f"hour {hour_now} of the day (ET, 1-24)",
        "date": root.findtext(".//Date"),
        "fuel_mix_mw": {f: round(mw, 1) for f, mw in sorted(fuel_totals.items(), key=lambda x: -x[1])},
        "total_generation_mw": round(total_mw, 1),
        "carbon_intensity_g_co2_per_kwh": round(weighted_g_per_kwh, 1),
    }


AESO_URL = "http://ets.aeso.ca/ets_web/ip/Market/Reports/CSDReportServlet"

# AESO fuel-specific emission factors (g CO2eq/kWh, operational)
AESO_FACTORS = {
    "COAL":            820, "COGENERATION":    400,
    "COMBINED CYCLE":  370, "DUAL FUEL":       600,
    "ENERGY STORAGE":    0, "GAS FIRED STEAM": 490,
    "HYDRO":             0, "OTHER":           400,
    "SIMPLE CYCLE":    600, "SOLAR":             0, "WIND": 0,
}


async def _aeso_alberta_intensity() -> dict:
    import re
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(AESO_URL)
        r.raise_for_status()
    rows = re.findall(r"<TR[^>]*>(.*?)</TR>", r.text, flags=re.IGNORECASE | re.DOTALL)
    fuel_totals: dict[str, float] = {}
    for row in rows:
        cells = re.findall(r"<TD[^>]*>(.*?)</TD>", row, flags=re.IGNORECASE | re.DOTALL)
        if len(cells) < 4:
            continue
        text = [re.sub(r"<[^>]+>", "", c).strip() for c in cells[:4]]
        name = text[0]
        if name in AESO_FACTORS:
            try:
                fuel_totals[name] = float(text[2])
            except ValueError:
                pass
    total = sum(fuel_totals.values())
    if total <= 0:
        return {"error": "AESO report returned no generation data"}
    intensity = sum(AESO_FACTORS[f] * mw for f, mw in fuel_totals.items()) / total
    return {
        "province": "Alberta",
        "source": "AESO Current Supply Demand Report (HTML scrape)",
        "fuel_mix_mw": {f: round(mw, 1) for f, mw in sorted(fuel_totals.items(), key=lambda x: -x[1])},
        "total_generation_mw": round(total, 1),
        "carbon_intensity_g_co2_per_kwh": round(intensity, 1),
    }


# Published annual-average intensities from ECCC's National Inventory Report
# (Category "Emission factors for electricity generation, by province, latest
# publication year"). Used as fallback for provinces without real-time feeds.
NIR_INTENSITY = {
    "QC": {"value": 1.5, "note": "Hydro-Québec fleet ~99% hydro."},
    "BC": {"value": 8,   "note": "BC Hydro ~90% hydro + biomass + wind."},
    "MB": {"value": 1.2, "note": "Manitoba Hydro ~97% hydro."},
    "NL": {"value": 25,  "note": "Newfoundland Power hydro-dominant, some oil generation on outports."},
    "NB": {"value": 250, "note": "NB Power mix: nuclear + hydro + oil + biomass."},
    "NS": {"value": 550, "note": "Nova Scotia Power coal + gas heavy; declining."},
    "PE": {"value": 320, "note": "Mostly imports from NB grid; small local wind."},
    "SK": {"value": 660, "note": "SaskPower coal + gas heavy; decarbonising."},
    "NT": {"value": 200, "note": "NWT hybrid diesel + hydro."},
    "NU": {"value": 800, "note": "Nunavut communities on diesel."},
    "YT": {"value": 90,  "note": "Yukon hydro + some diesel backup."},
}


@safe_tool
async def get_grid_carbon_intensity(province: str) -> dict:
    """Current or best-known Canadian provincial electricity carbon intensity.

    province: 2-letter code (ON, AB, QC, BC, MB, SK, NB, NS, PE, NL, NT, NU, YT).

    Sources per province:
    - **ON** — real-time from IESO Generator Output & Capability XML
    - **AB** — real-time from AESO Current Supply Demand HTML scrape
    - **QC / BC / MB / NL / NB / NS / PE / SK / NT / NU / YT** —
      annual-average value from ECCC National Inventory Report (no real-time
      feed publicly available)

    Emission factors are operational only, not lifecycle. Units: gCO2eq/kWh.
    """
    p = province.upper()
    if p == "ON":
        return await _ieso_ontario_intensity()
    if p == "AB":
        return await _aeso_alberta_intensity()
    if p in NIR_INTENSITY:
        info = NIR_INTENSITY[p]
        return {
            "province": p,
            "source": "ECCC National Inventory Report — annual average (no real-time feed)",
            "carbon_intensity_g_co2_per_kwh": info["value"],
            "note": info["note"],
        }
    return {"error": f"unknown province code '{province}'"}


if __name__ == "__main__":
    mcp.run()
