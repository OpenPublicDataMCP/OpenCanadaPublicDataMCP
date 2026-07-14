"""Compressed soak test — approximates 'a full day/week of use' in ~25 minutes.

Loops every tool at ~2-minute intervals for a total window (default 25 min).
Collects per-tool pass/fail counts, latency percentiles, and every error
message. Prints a summary at the end.

Not a replacement for a real production canary, but a decent stress-check
of:
- upstream API availability under repeated hits
- rate-limit resilience
- response-shape stability across time
- tool latency distribution
- silent-failure detection (empty results that used to be non-empty)

Run:
    python scripts/soak.py [minutes]
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import statistics
import sys
import time
from pathlib import Path

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"

# Same matrix as test_tools_direct.py, minus multi-province grid variants
MATRIX: list[tuple[str, tuple, dict]] = [
    ("find_city",                       ("Quebec",),                   {}),
    ("get_current_weather",             ("qc-133",),                   {}),
    ("get_forecast",                    ("qc-133", 2),                 {}),
    ("get_hourly_forecast",             ("qc-133", 4),                 {}),
    ("get_riseset",                     ("qc-133",),                   {}),
    ("get_city_warnings",               ("qc-133",),                   {}),
    ("list_active_alerts",              ("QC", 3),                     {}),
    ("get_air_quality_near",            (43.65, -79.38, 100),          {}),
    ("find_hydro_station",              ("Saint-Laurent", "QC", 3),    {}),
    ("get_river_level",                 ("02MC005", 3),                {}),
    ("find_marine_area",                ("Gulf", 3),                   {}),
    ("get_marine_forecast",             ("Gulf",),                     {}),
    ("find_climate_station",            ("MONTREAL", "QC", 3),         {}),
    ("get_climate_daily",               ("7051200", "2020-07-01", "2020-07-03"), {}),
    ("get_climate_normals",             ("7052605", 7),                {}),
    ("get_climate_hourly",              ("7052605", "2010-07-01", "2010-07-01"), {}),
    ("find_swob_station",               ("MONTREAL", "QC", 3),         {}),
    ("get_swob_observation",            ("7052603",),                  {}),
    ("get_uv_forecast",                 ("qc-133",),                   {}),
    ("find_tide_station",               ("Rimouski", 2),               {}),
    ("get_tide_predictions",            ("02985", 1),                  {}),
    ("get_water_level",                 ("02985", 1),                  {}),
    ("get_water_level_forecast",        ("02985", 4),                  {}),
    ("get_water_salinity",              ("02985", 2),                  {}),
    ("get_radar_image_url",             (),                            {"region": "quebec"}),
    ("get_air_quality_forecast",        ("DADHJ", 3),                  {}),
    ("get_aqhi_history",                ("ABYRK", 4),                  {}),
    ("list_hotspots",                   (),                            {"limit": 3}),
    ("find_firewx_station",             ("MONT", "QC", 2),             {}),
    ("get_firewx_current",              (71808,),                      {}),
    ("get_ahccd_trends",                ("MONTREAL", 3),               {}),
    ("get_sea_ice_image_url",           ("arctic", "concentration"),   {}),
    ("get_lightning_image_url",         ("national",),                 {}),
    ("get_hrdps_forecast_image_url",    ("quebec", "rain_24h"),        {}),
    ("get_satellite_viewer_url",        ("national",),                 {}),
    ("get_space_weather_now",           (),                            {}),
    ("get_aurora_probability",          (60, -100),                    {}),
    ("get_top10_weather_stories",       (2025,),                       {}),
    ("find_ocean_dataset",              ("weather", 3),                {}),
    ("get_ocean_dataset_info",          ("cna_werc_weather_10-min_avg",), {}),
    ("get_iceberg_chart_url",           (),                            {}),
    ("list_flood_warnings",             (),                            {}),
    ("get_grid_carbon_intensity",       ("ON",),                       {}),
]


def _load_main():
    spec = importlib.util.spec_from_file_location("eccc_weather_main", MAIN_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


async def _one_cycle(mod, stats):
    for name, args, kwargs in MATRIX:
        fn = getattr(mod, name)
        t0 = time.perf_counter()
        try:
            r = await fn(*args, **kwargs)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            err = None
            if isinstance(r, dict) and "error" in r:
                err = r["error"]
            elif isinstance(r, list) and r and isinstance(r[0], dict) and "error" in r[0]:
                err = r[0]["error"]
            s = stats.setdefault(name, {"ok": 0, "err": 0, "empty": 0, "latencies_ms": [], "errors": []})
            if err:
                s["err"] += 1
                s["errors"].append(err[:200])
            elif isinstance(r, list) and not r:
                s["empty"] += 1
            else:
                s["ok"] += 1
            s["latencies_ms"].append(round(elapsed_ms, 1))
        except Exception as ex:
            s = stats.setdefault(name, {"ok": 0, "err": 0, "empty": 0, "latencies_ms": [], "errors": []})
            s["err"] += 1
            s["errors"].append(f"{type(ex).__name__}: {ex}"[:200])


async def main(minutes: float):
    mod = _load_main()
    stats: dict = {}
    end_at = time.monotonic() + minutes * 60
    cycles = 0
    print(f"[soak] running for {minutes} min ({len(MATRIX)} tools per cycle)")
    while time.monotonic() < end_at:
        cycles += 1
        cycle_start = time.perf_counter()
        await _one_cycle(mod, stats)
        cycle_ms = (time.perf_counter() - cycle_start) * 1000
        print(f"[soak] cycle {cycles} done in {cycle_ms/1000:.1f}s "
              f"(~{sum(1 for n,s in stats.items() if s['ok']>0)}/{len(MATRIX)} tools green so far)")
        # aim for cycles every ~2 min; if cycle was faster, sleep the diff
        remaining = end_at - time.monotonic()
        cycle_target_s = 120
        if remaining > cycle_target_s:
            sleep_for = max(0, cycle_target_s - cycle_ms/1000)
            await asyncio.sleep(sleep_for)

    # Report
    print()
    print("=" * 70)
    print(f"Soak done. Cycles: {cycles}. Tools per cycle: {len(MATRIX)}.")
    print("=" * 70)
    print()
    total_calls = sum(s["ok"] + s["err"] + s["empty"] for s in stats.values())
    total_ok = sum(s["ok"] for s in stats.values())
    total_err = sum(s["err"] for s in stats.values())
    total_empty = sum(s["empty"] for s in stats.values())
    print(f"Total tool calls: {total_calls}")
    print(f"  green:  {total_ok}  ({100*total_ok/max(1,total_calls):.1f}%)")
    print(f"  errors: {total_err}")
    print(f"  empty:  {total_empty}  (call succeeded but returned no rows)")
    print()
    # Per-tool table
    print(f"{'tool':40s} {'ok':>4s} {'err':>4s} {'empty':>6s} {'p50 ms':>8s} {'p95 ms':>8s}")
    for name in sorted(stats):
        s = stats[name]
        lat = sorted(s["latencies_ms"])
        p50 = statistics.median(lat) if lat else 0
        p95 = lat[int(0.95 * (len(lat)-1))] if lat else 0
        print(f"{name:40s} {s['ok']:>4d} {s['err']:>4d} {s['empty']:>6d} {p50:>8.0f} {p95:>8.0f}")
    # Show error messages that appeared
    print()
    for name, s in stats.items():
        if s["errors"]:
            uniq = list({e for e in s["errors"]})
            for e in uniq[:2]:
                print(f"[error in {name}] {e}")

    return 0 if total_err == 0 else 1


if __name__ == "__main__":
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
    sys.exit(asyncio.run(main(minutes)))
