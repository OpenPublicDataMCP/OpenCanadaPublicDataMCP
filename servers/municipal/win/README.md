# win-opendata

MCP server for [City of Winnipeg open data](https://data.winnipeg.ca). ~495 datasets. Socrata-based. No API key.

## Tools

| Tool | What it does |
|---|---|
| `search_win_datasets(query, limit=10)` | Full-text search |
| `get_win_dataset(dataset_id)` | Metadata for one Socrata 4x4 ID |
| `list_recent_win_datasets(limit=10)` | Most recently updated |
| `list_win_categories()` | Domain categories with counts |
| `list_win_datasets_by_category(category, limit=10)` | Filter by category |
| `query_win_dataset(dataset_id, limit, where, order)` | SoQL query |
| `get_win_stats()` | Portal counts |

## Install + test

```bash
cd servers/municipal/win
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -v tests/
```
