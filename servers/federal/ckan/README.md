# opencanada-ckan-mcp

MCP server for the [Open Government Canada CKAN portal](https://open.canada.ca/data/).
~47,000 published federal datasets across every domain. No API key.

## Tools

| Tool | What it does |
|---|---|
| `search_datasets(query, limit=10)` | Full-text search across ~47k datasets. |
| `get_dataset(id_or_name)` | Full metadata for one dataset — description, temporal + geographic coverage, license, contacts. |
| `get_dataset_resources(id_or_name)` | Download-able resources — file URLs, formats (CSV / JSON / XML / geojson / API), sizes. |
| `list_recent_datasets(limit=10)` | Most recently updated datasets portal-wide. |
| `list_organizations(query=None, limit=20)` | Search organizations that publish datasets (~350 total). |
| `list_datasets_by_organization(organization, limit=10)` | Datasets from a specific org — use `name` field from list_organizations. |
| `get_ckan_stats()` | Portal-wide counts. |

## Install

```bash
cd servers/federal/ckan
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Add to Claude Desktop

```json
{
  "mcpServers": {
    "opencanada-ckan": {
      "command": "/absolute/path/to/servers/federal/ckan/.venv/bin/python",
      "args": ["/absolute/path/to/servers/federal/ckan/main.py"]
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

CKAN is the underlying platform. Datasets ("packages") group one or more
downloadable "resources". Discovery workflow:

1. `search_datasets("wildfire")` → find candidates
2. `get_dataset(name)` → read metadata + description
3. `get_dataset_resources(name)` → grab file URLs to download
