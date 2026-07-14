# represent-canada

MCP server wrapping OpenNorth's Represent API — every Canadian elected official (federal MPs, provincial MLAs/MPPs/MNAs, municipal councillors + mayors) cross-referenced to postal codes and district boundaries.

## Tools

- `get_representatives_by_postal_code("K1A 0A9")` — all reps whose district contains that postal code
- `search_representatives(name, representative_set, district, limit)`
- `list_representative_sets(limit)` — every legislature + council covered
- `list_boundary_sets(limit)` — every district-boundary dataset

Free, no key. Third-party (OpenNorth non-profit) but the most comprehensive source of Canadian elected-official data with postal-code resolution.
