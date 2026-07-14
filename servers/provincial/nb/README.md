# nb-opendata

MCP server for [gnb.socrata.com](https://gnb.socrata.com). ~1,300 datasets. Socrata-based. No API key.

## Tools

| Tool | What it does |
|---|---|
| `search_nb_datasets(query, limit=10)` | Full-text search. |
| `get_nb_dataset(dataset_id)` | Metadata for one Socrata 4x4 ID. |
| `list_recent_nb_datasets(limit=10)` | Most recently updated. |
| `list_nb_categories()` | Domain categories with counts. |
| `list_nb_datasets_by_category(category, limit=10)` | Filter by category. |
| `query_nb_dataset(dataset_id, limit=10, where=None, order=None)` | SoQL query — rows-as-JSON. |
| `get_nb_stats()` | Portal counts. |

## Install + test

```bash
cd servers/provincial/ns
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
pytest -v tests/
```
