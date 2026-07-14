# mtl-donnees

MCP server for [Ville de Montréal open data](https://donnees.montreal.ca). ~402 datasets. No API key.

## Tools

| Tool | What it does |
|---|---|
| `search_datasets(query, limit=10)` | Full-text search |
| `get_dataset(id_or_name)` | Full metadata |
| `get_dataset_resources(id_or_name)` | Download URLs + formats |
| `list_organizations(query=None, limit=20)` | Publishers |
| `list_datasets_by_organization(organization, limit=10)` | Filter by publisher |
| `list_recent_datasets(limit=10)` | Most recently updated |
| `list_top_publishers(limit=15)` | Facet: top publishers by count |
| `get_stats()` | Portal-wide counts |

## Install + run

```bash
cd servers/municipal/mtl
python -m venv .venv
source .venv/bin/activate
pip install -e .
python main.py
```

## Add to Claude Desktop

```json
{
  "mcpServers": {
    "mtl-donnees": {
      "command": "/abs/path/to/servers/municipal/mtl/.venv/bin/python",
      "args": ["/abs/path/to/servers/municipal/mtl/main.py"]
    }
  }
}
```
