# edm-opendata

MCP server for [City of Edmonton open data](https://data.edmonton.ca). ~2,059 datasets. Socrata-based. No API key.

## Tools

| Tool | What it does |
|---|---|
| `search_edm_datasets(query, limit=10)` | Full-text search |
| `get_edm_dataset(dataset_id)` | Metadata for one Socrata 4x4 ID |
| `list_recent_edm_datasets(limit=10)` | Most recently updated |
| `list_edm_categories()` | Domain categories with counts |
| `list_edm_datasets_by_category(category, limit=10)` | Filter by category |
| `query_edm_dataset(dataset_id, limit, where, order)` | SoQL query |
| `get_edm_stats()` | Portal counts |

## Install + test

```bash
cd servers/municipal/edm
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -v tests/
```
