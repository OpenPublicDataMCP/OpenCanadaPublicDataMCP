# OpenCanadaPublicDataMCP

**A list of MCP (Model Context Protocol) servers exposing Canadian public
data — federal, provincial, regional, territorial, and municipal — so any
MCP-compatible AI agent can query everything without writing API glue
code.**

~500 tools. All tested against live upstreams. No API keys required.

## Why

Canada publishes an enormous amount of open data — federal, provincial,
regional, territorial, municipal. For this data to be used by AI more
easily, an MCP layer to make it queryable by an AI agent was created. The
data can be queried through natural language. MCP servers existed for
Norway, the UK, and Japan. However, comprehensive ones did not seem to
exist for Canada. This project attempts to close that gap. One repo covers most
jurisdictions, with no API keys or 'glue code' required.

## What can I ask it?

Once installed you can type natural-language prompts into any MCP-compatible
AI client (Claude Desktop, Claude Code, Cursor, ChatGPT Desktop, OpenClaw,
Hermes Agent, etc.) and get real answers pulled from official Canadian sources. A few examples:

- *"What is Canada's unemployment rate right now, and which province has
  it worst?"*
- *"What's the current wait time at the Peace Bridge and Windsor-Detroit
  Tunnel?"*
- *"Any active BC wildfires over 100 hectares? Any of them 'of note'?"*
- *"Find the top 5 most-cited Canadian climate-change papers since 2020."*
- *"What did MPs say about `Bill C-30` in the House this month?"*
- *"Which federal contracts over \$1M were awarded to CGI Group in the
  last year?"*
- *"What was the Toronto Centre riding result in the 2021 federal
  election?"*
- *"Who are the top 5 highest-paid staff at Sunnybrook Hospital in the Ontario
  Sunshine List?"*
- *"What federal consultations are open right now on climate policy?"*
- *"Show me the last 5 VIA Rail trains and any that are running late."*

## Categories at a glance

| Tier | Servers | What they cover |
|---|---:|---|
| **Federal** | 36 | Weather, air quality, water levels, climate history, Statistics Canada, Bank of Canada, tax filings, contracts, grants, travel expenses, ATIP requests, recalls, border wait times, transit, VIA Rail, corporations, wages, geographic names, court decisions, elections, academic literature, Hansard, consultations, and more |
| **Provincial** | 16 | Data catalogues for BC, AB, SK, MB, ON, QC, NB, NS, PE, NL, plus provincial 511 (BC/AB/ON), Ontario Sunshine List, Ontario public health, BC wildfires |
| **Regional** | 4 | Durham, Niagara, Peel, York regional data portals |
| **Territorial** | 2 | Yukon + Northwest Territories catalogues |
| **Utility** | 3 | Real-time grid operators (Alberta AESO, Ontario IESO) + Hydro-Québec open data (real-time outages) |
| **Municipal** | 34 | Toronto (6 servers: main catalogue + DineSafe + short-term rentals + building permits + safety + emergency), plus Montreal, Vancouver, Calgary, Edmonton, Ottawa, Winnipeg, Halifax, Kingston, Kitchener, Waterloo, Guelph, Windsor, Sudbury, Fredericton, Hamilton, Mississauga, Brampton, London, Barrie, Kelowna, Victoria, Saskatoon, Thunder Bay, and more |

## Install one server (fastest way to try it)

```bash
git clone https://github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP.git
cd OpenCanadaPublicDataMCP/servers/federal/eccc-weather
python3 -m venv .venv
./.venv/bin/pip install -e .
```

The instructions below use Claude Desktop as the example client, but any
MCP-compatible client works (Claude Code, Cursor, ChatGPT Desktop, Hermes
Agent, OpenClaw, etc.) — just adapt the config to your client's format.

Then add this to your Claude Desktop config:

```json
{
  "mcpServers": {
    "eccc-weather": {
      "command": "/absolute/path/to/servers/federal/eccc-weather/.venv/bin/python",
      "args": ["/absolute/path/to/servers/federal/eccc-weather/main.py"]
    }
  }
}
```

Restart Claude Desktop. You now have 43 weather + air-quality + tide +
wildfire tools available.

## Install all 99 servers

```bash
./scripts/install-all.sh
python3 scripts/gen-claude-desktop-config.py > claude_desktop.json
```

Then merge `claude_desktop.json` into your Claude Desktop config file:
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

After restarting Claude Desktop, all 99 servers will show up.

**Homelab / smaller model caveat:** running all 99 servers will mean loading
~500 tools into context. Small models (<32B) may struggle with tool
selection at that scale. It is recommended to add only the servers you will actually use for a
lighter footprint. Newer Claude Desktop versions load MCP tool schemas
lazily so this is less of a concern than it used to be.

## Design principles

- **No API keys.** Every tool works without registration.
- **stdio transport.** Each server runs standalone as an MCP stdio process
  (same transport Claude Desktop uses).
- **Safe by default.** Every tool wraps upstream errors into structured
  `{"error": "…"}` responses. No crashes.
- **Live tests.** Each server has a pytest suite that hits real upstream
  APIs so schema drift shows up as red tests, not silent bugs.
- **Static per-server venvs.** No cross-server dependency conflicts.

## Run the test suite

```bash
# One server
cd servers/federal/eccc-weather
./.venv/bin/pytest -q

# Whole repo
for d in servers/*/*/; do [ -d "$d/.venv" ] && \
  "$d/.venv/bin/pytest" -q --tb=no "$d/tests/" 2>/dev/null; done
```

## Adding a new server

1. Copy one of the templates that matches the upstream style:
   - CKAN → `servers/provincial/on`
   - Socrata → `servers/provincial/ns`
   - Opendatasoft → `servers/municipal/van`
   - ArcGIS Hub DCAT → `servers/municipal/ott`
2. Rewrite `main.py`, `pyproject.toml`, and `tests/test_tools_direct.py`
   for the new source.
3. Add the path to `scripts/install-all.sh` and
   `scripts/gen-claude-desktop-config.py`.
4. `python3 -m venv .venv && ./.venv/bin/pip install -e ".[test]" && ./.venv/bin/pytest -q`

## License

MIT. See [LICENSE](LICENSE).

## Built with AI

The code in this repo was written with Claude Code (Anthropic's CLI coding
agent) as the primary developer, with human direction on architecture,
scoping, and testing.

Each server is a thin FastMCP wrapper around a public HTTPS endpoint (CKAN,
Socrata, Opendatasoft, ArcGIS Hub DCAT, or the source's own REST API). No
hidden logic, no data storage, no auth flow. Every server was tested
against its live upstream before commit — read the source, it's short.

## Prior art + credits

- Norway — [allemannsdata.com](https://allemannsdata.com/) — Norwegian public data.
- UK — [OpenUKPublicDataMCP](https://github.com/HappyMonkeyAI/OpenUKPublicDataMCP) — UK public data.
- Japan — [japan-gov-mcp](https://github.com/Agentic-governance/japan-gov-mcp) — Japanese public data.

This repo takes their pattern and applies it to Canada's much wider
jurisdictional structure — federal + 10 provinces + 3 territories + a
long tail of cities all publishing their own data.
