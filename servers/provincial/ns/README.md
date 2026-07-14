# ns-opendata

MCP server for [data.novascotia.ca](https://data.novascotia.ca). ~1,270 datasets. Socrata-based. No API key.

## Tools

| Tool | What it does |
|---|---|
| `search_ns_datasets(query, limit=10)` | Full-text search. |
| `get_ns_dataset(dataset_id)` | Metadata for one Socrata 4x4 ID. |
| `list_recent_ns_datasets(limit=10)` | Most recently updated. |
| `list_ns_categories()` | Domain categories with counts. |
| `list_ns_datasets_by_category(category, limit=10)` | Filter by category. |
| `query_ns_dataset(dataset_id, limit=10, where=None, order=None)` | SoQL query — rows-as-JSON. |
| `get_ns_stats()` | Portal counts. |

## Install + test

```bash
cd servers/provincial/ns
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -v tests/
```
