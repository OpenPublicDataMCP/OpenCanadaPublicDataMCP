# phac

MCP server for Public Health Agency of Canada surveillance data from `health-infobase.canada.ca`.

## Tools

- `get_covid_by_province(province_name, limit)` — weekly COVID reports
- `get_covid_latest_snapshot()` — latest snapshot per province
- `get_covid_vaccination()` — cumulative vaccination per province
- `get_mpox_cases()` — mpox case counts
- `get_sti_surveillance()` — chlamydia/gonorrhea/syphilis national trend

Feeds cached in memory for 15 min.
