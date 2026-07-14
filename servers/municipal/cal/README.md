# cal-opendata

MCP server for [City of Calgary open data](https://data.calgary.ca). ~936 datasets. Socrata-based. No API key.

## Tools

| Tool | What it does |
|---|---|
| `search_cal_datasets(query, limit=10)` | Full-text search |
| `get_cal_dataset(dataset_id)` | Metadata for one Socrata 4x4 ID |
| `list_recent_cal_datasets(limit=10)` | Most recently updated |
| `list_cal_categories()` | Domain categories with counts |
| `list_cal_datasets_by_category(category, limit=10)` | Filter by category |
| `query_cal_dataset(dataset_id, limit, where, order)` | SoQL query |
| `get_cal_stats()` | Portal counts |

## Install + test

```bash
cd servers/municipal/cal
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -v tests/
```
