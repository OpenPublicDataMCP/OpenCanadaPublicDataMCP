#!/usr/bin/env python3
"""Generate a Claude Desktop config snippet listing every server.

Usage:
    python3 scripts/gen-claude-desktop-config.py > claude_desktop.json

Then merge the "mcpServers" object into your existing config file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

SERVERS = [
    ("eccc-weather",   "servers/federal/eccc-weather"),
    ("boc-rates",      "servers/federal/boc"),
    ("statcan",        "servers/federal/statcan"),
    ("opencanada-ckan","servers/federal/ckan"),
    ("parl-canada",     "servers/federal/parl"),
    ("quakes-canada",   "servers/federal/quakes"),
    ("hc-dpd",          "servers/federal/dpd"),
    ("can-airports",    "servers/federal/airports"),
    ("can-bikeshare",   "servers/federal/bikeshare"),
    ("phac",            "servers/federal/phac"),
    ("ircc",            "servers/federal/ircc"),
    ("represent-canada", "servers/federal/represent"),
    ("census-2021",     "servers/federal/census"),
    ("can-transit",     "servers/federal/transit"),
    ("dfo-gis",         "servers/federal/dfo"),
    ("nb-opendata",      "servers/provincial/nb"),
    ("qc-donneesquebec", "servers/provincial/qc"),
    ("ns-opendata",      "servers/provincial/ns"),
    ("on-datacatalogue", "servers/provincial/on"),
    ("bc-databc",        "servers/provincial/bc"),
    ("ab-openalberta",   "servers/provincial/ab"),
    ("mtl-donnees",      "servers/municipal/mtl"),
    ("tor-opendata",     "servers/municipal/tor"),
    ("edm-opendata",     "servers/municipal/edm"),
    ("cal-opendata",     "servers/municipal/cal"),
    ("win-opendata",     "servers/municipal/win"),
    ("van-opendata",     "servers/municipal/van"),
    ("ott-opendata",     "servers/municipal/ott"),
    ("pe-opendata",      "servers/provincial/pe"),
    ("mb-opendata",      "servers/provincial/mb"),
    ("hal-opendata",     "servers/municipal/hal"),
    ("king-opendata",    "servers/municipal/king"),
    ("sk-opendata",      "servers/provincial/sk"),
    ("yt-opendata",      "servers/territorial/yt"),
    ("nt-opendata",      "servers/territorial/nt"),
    ("miss-opendata",    "servers/municipal/miss"),
    ("bur-opendata",     "servers/municipal/bur"),
    ("ham-opendata",     "servers/municipal/ham"),
    ("lon-opendata",     "servers/municipal/lon"),
    ("bra-opendata",     "servers/municipal/bra"),
    ("bar-opendata",     "servers/municipal/bar"),
    ("kel-opendata",     "servers/municipal/kel"),
    ("vic-opendata",     "servers/municipal/vic"),
    ("mha-opendata",     "servers/municipal/mha"),
    ("nwm-opendata",     "servers/municipal/nwm"),
    ("pick-opendata",    "servers/municipal/pick"),
    ("tbay-opendata",    "servers/municipal/tbay"),
    ("sask-opendata",    "servers/municipal/sask"),
    ("durham-opendata",  "servers/regional/durham"),
    ("abb-opendata",     "servers/municipal/abb"),
    ("hydro-qc-opendata", "servers/utility/hydro-qc"),
    ("on-511",           "servers/provincial/on-511"),
    ("aeso-alberta-grid", "servers/utility/aeso"),
    ("ieso-ontario-grid", "servers/utility/ieso"),
    ("aqhi-canada",       "servers/federal/aqhi"),
    ("hydrometric-canada", "servers/federal/hydrometric"),
    ("climate-canada",    "servers/federal/climate"),
    ("canada-recalls",    "servers/federal/recalls"),
    ("canada-border-wait", "servers/federal/border"),
    ("gbif-canada",       "servers/federal/gbif"),
    ("canada-contracts",  "servers/federal/contracts"),
    ("canada-legal",      "servers/federal/legal"),
    ("ab-511",            "servers/provincial/ab-511"),
    ("nrcan-gis",         "servers/federal/nrcan-gis"),
    ("canada-grants",     "servers/federal/grants"),
    ("canada-atip",       "servers/federal/atip"),
    ("canada-travel-hospitality", "servers/federal/travel"),
    ("fred-opendata",     "servers/municipal/fred"),
    ("wind-opendata",     "servers/municipal/wind"),
    ("sud-opendata",      "servers/municipal/sud"),
    ("corporations-canada", "servers/federal/corporations"),
    ("jobbank-wages",     "servers/federal/jobbank"),
    ("geonames-canada",   "servers/federal/geonames"),
    ("viarail",           "servers/federal/viarail"),
    ("tor-dinesafe",      "servers/municipal/tor-dinesafe"),
    ("bc-511",            "servers/provincial/bc-511"),
    ("on-sunshine",       "servers/provincial/on-sunshine"),
    ("tor-str",           "servers/municipal/tor-str"),
    ("tor-permits",       "servers/municipal/tor-permits"),
    ("bc-wildfire",       "servers/provincial/bc-wildfire"),
    ("kit-opendata",      "servers/municipal/kit"),
    ("gue-opendata",      "servers/municipal/gue"),
    ("wtl-opendata",      "servers/municipal/wtl"),
    ("york-opendata",     "servers/regional/york"),
    ("niagara-opendata",  "servers/regional/niagara"),
    ("peel-opendata",     "servers/regional/peel"),
    ("tor-safety",        "servers/municipal/tor-safety"),
    ("tor-emergency",     "servers/municipal/tor-emergency"),
    ("canada-fuel-prices", "servers/federal/fuel"),
    ("canada-elections",  "servers/federal/elections"),
    ("on-health",         "servers/provincial/on-health"),
    ("canada-academic",   "servers/federal/academic"),
    ("canada-hansard",    "servers/federal/hansard"),
    ("canada-consultations", "servers/federal/consultations"),
    ("nl-opendata",       "servers/provincial/nl"),
    ("tor-transit",       "servers/municipal/tor-transit"),
    ("npri-canada",       "servers/federal/npri"),
    ("canada-immigration", "servers/federal/immigration"),
]

config = {"mcpServers": {}}
for name, subpath in SERVERS:
    server_dir = REPO / subpath
    python_path = server_dir / ".venv" / "bin" / "python"
    main_py = server_dir / "main.py"
    config["mcpServers"][name] = {
        "command": str(python_path),
        "args": [str(main_py)],
    }

json.dump(config, sys.stdout, indent=2)
sys.stdout.write("\n")
