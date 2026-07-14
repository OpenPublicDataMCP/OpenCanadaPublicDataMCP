# boc-rates-mcp

MCP server exposing Bank of Canada rates, FX, bond yields, and CPI via the
public [Valet API](https://www.bankofcanada.ca/valet/). No API key required.

## Tools (21)

### Rates
| Tool | What it does |
|---|---|
| `get_policy_rate()` | Target for the overnight rate (Bank Rate). |
| `get_prime_rate()` | Canadian prime lending rate. |
| `get_corra()` | CORRA — Canadian Overnight Repo Rate Average (daily). |
| `get_treasury_bill_yields()` | GoC T-bill yields — 1m / 3m / 6m / 1y. |
| `get_bond_yields()` | GoC benchmark bond yields — 2y / 5y / 10y / long. |
| `get_real_return_bond_yield()` | Long-term real (after-inflation) yield. |

### FX
| Tool | What it does |
|---|---|
| `get_exchange_rate(pair)` | Latest daily FX rate (e.g. `USD/CAD`). |
| `get_exchange_rate_history(pair, start_date, end_date)` | Historical daily FX rates. |
| `get_effective_exchange_rate()` | Canadian Effective Exchange Rate index — trade-weighted CAD. |

### Inflation
| Tool | What it does |
|---|---|
| `get_cpi()` | Total CPI + core + BoC-preferred core measures (trim, common, median). |
| `get_consumer_inflation_expectations()` | 1-year-ahead inflation expectations by demographic (age + education). |

### Yield curve
| Tool | What it does |
|---|---|
| `get_yield_curve_spreads()` | 2s10s, 3m10y, 2s5s, 5s30s in basis points. Recession signal watchers use these. |

### Consumer + business rates
| Tool | What it does |
|---|---|
| `get_chartered_bank_rates()` | Conventional 5yr mortgage + personal fixed term + savings (POSTED rates). |
| `get_gic_rates()` | 1y / 3y / 5y GIC posted rates. |

### Money supply
| Tool | What it does |
|---|---|
| `get_monetary_aggregates()` | M1+, M1++, M2++ YoY growth rates. |

### Survey series (BOS + FSR)
| Tool | What it does |
|---|---|
| `find_bos_series(topic, limit)` | Search Business Outlook Survey series by topic. Series names change per quarter — this returns matches to feed into `get_boc_observations`. |
| `find_fsr_series(topic, limit)` | Search Financial Stability Report series by topic. |

### Generic
| Tool | What it does |
|---|---|
| `list_boc_series(query, limit=10)` | Search ~15,000 published time-series by name or label. |
| `get_boc_series_info(series_name)` | Metadata for one series. |
| `get_boc_observations(series_name, start_date, end_date, recent)` | Time-series values. Provide a date range or `recent=N`. |

## Install

```bash
cd servers/federal/boc
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Add to Claude Desktop

```json
{
  "mcpServers": {
    "boc-rates": {
      "command": "/absolute/path/to/servers/federal/boc/.venv/bin/python",
      "args": ["/absolute/path/to/servers/federal/boc/main.py"]
    }
  }
}
```

## Testing

```bash
pip install -e '.[test]'
pytest -v tests/
```

## Data source

Bank of Canada Valet API is the authoritative public interface. Every tool
here calls it directly — no scraping, no cached mirrors. Data reflects the
BoC's own publication schedule (daily for rates + FX, monthly for CPI).
