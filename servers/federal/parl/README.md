# parl-canada

MCP server for Parliament of Canada. Wraps two authoritative public XML feeds — no auth.

- MPs: `ourcommons.ca/Members/en/search/xml`
- Bills: `parl.ca/legisinfo/en/bills/xml`

## Tools

| Tool | What it does |
|---|---|
| `search_mps(name, party, province, current_only, limit)` | Filter across 1,233 historical + current MPs |
| `get_mp(person_id)` | Full record for one MP |
| `count_mps_by_party(current_only)` | House composition snapshot |
| `count_mps_by_province(current_only)` | Seats per province |
| `search_bills(parliament, query, status, limit)` | Filter bills in a session |
| `get_bill(number, parliament)` | Fetch by formatted number (C-1, S-1, etc) |
| `list_recent_bills(parliament, limit)` | Sorted by latest activity |
| `get_parl_stats(parliament)` | Session totals |

Both XML feeds are cached in memory for 1 hour.
