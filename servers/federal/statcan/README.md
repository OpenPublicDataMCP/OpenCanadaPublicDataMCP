# statcan-mcp

MCP server for Statistics Canada via the [Web Data Service (WDS)](https://www.statcan.gc.ca/en/developers/wds). No API key.

Covers headline indicators plus generic table/vector search over the ~8,200
published cubes.

## Tools

### Headline indicators
| Tool | What it does |
|---|---|
| `get_unemployment_rate()` | LFS unemployment rate, Canada, 15+, seasonally adjusted (monthly). |
| `get_cpi_all_items()` | Consumer Price Index all-items, Canada (monthly, 2002=100 base). |
| `get_gdp_monthly()` | Monthly real GDP, all industries, chained 2017 dollars, SAAR. |
| `get_population()` | Population estimate for Canada (quarterly). |

### Generic
| Tool | What it does |
|---|---|
| `find_statcan_table(query, limit=15)` | Search 8,200 published tables (cubes) by title. |
| `get_table_metadata(product_id)` | Table dimensions + date range + release schedule. |
| `get_vector_info(vector_id)` | Metadata for one time series. |
| `get_vector_data(vector_id, latest_n=12)` | Time-series values (most recent N observations). |

## Install

```bash
cd servers/federal/statcan
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Add to Claude Desktop

```json
{
  "mcpServers": {
    "statcan": {
      "command": "/absolute/path/to/servers/federal/statcan/.venv/bin/python",
      "args": ["/absolute/path/to/servers/federal/statcan/main.py"]
    }
  }
}
```

## Testing

```bash
pip install -e '.[test]'
pytest -v tests/
```

## Notes

StatCan WDS uses POST for data endpoints. Vectors are individual time series
(e.g. `v2062815` = unemployment rate); cubes are tables that group vectors
along dimensions (geography, characteristic, seasonal adjustment, etc). Use
`find_statcan_table` to discover cubes, `get_table_metadata` to see what
vectors it contains, then `get_vector_data` to fetch values.
