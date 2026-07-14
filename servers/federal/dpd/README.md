# hc-dpd

MCP server for [Health Canada Drug Product Database](https://health-products.canada.ca/dpd-bdpp/). No auth. ~150k drug products approved for sale in Canada.

## Tools

| Tool | What it does |
|---|---|
| `search_drug_by_brand(brand, limit)` | Search by brand name (case-insensitive prefix) |
| `search_drug_by_active_ingredient(ingredient, limit)` | Search by AI (e.g. 'ibuprofen', 'ozempic') |
| `get_drug_by_din(din)` | Retrieve one drug by Drug Identification Number |
| `get_active_ingredients(drug_code)` | AIs + strengths for one drug |
| `get_drug_status(drug_code)` | Marketing status history |
