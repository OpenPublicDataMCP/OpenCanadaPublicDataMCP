"""Canadian federal election results MCP server.

Wraps the Elections Canada Official Voting Results datastores via
Open Gov CKAN. Riding + candidate + party-level results for the two
most recent federal elections with datastore access:

  - 44th General Election (2021) — default
  - 43rd General Election (2019)
"""

from __future__ import annotations

import functools

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://open.canada.ca/data/en/api/action/datastore_search"

# Multi-year table map. Election-year value = year the vote happened.
ELECTIONS = {
    2021: {
        "riding":    "d9ff2144-4591-4ef5-b313-be5012eca3be",  # Table 11
        "candidate": "8d6380a6-c1a3-4a19-b2ca-df0228ab4ddd",  # Table 12
        "party":     "7961f6e7-be2b-48b9-b1c6-914a399990bd",  # Table 8
    },
    2019: {
        "riding":    "fce53469-baac-4e35-adcb-8cf9883aff0c",  # Table 11
        "candidate": "23253a8d-88d7-4710-8945-10ec896e5a11",  # Table 12
        "party":     "f35f83d4-d333-43ed-89d9-ddead330f6f9",  # Table 8
    },
}
DEFAULT_YEAR = 2021

# Backward-compat aliases (server started as 2021-only)
RIDING_ID = ELECTIONS[DEFAULT_YEAR]["riding"]
CANDIDATE_ID = ELECTIONS[DEFAULT_YEAR]["candidate"]
PARTY_ID = ELECTIONS[DEFAULT_YEAR]["party"]

TIMEOUT = 30.0
UA = {"User-Agent": "canada-elections-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-elections")


def safe_tool(_fn=None, /):
    def _wrap(fn):
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            try:
                return await fn(*args, **kwargs)
            except httpx.TimeoutException:
                err = f"upstream timeout after {TIMEOUT}s"
            except httpx.HTTPStatusError as e:
                err = f"upstream HTTP {e.response.status_code}"
            except httpx.RequestError as e:
                err = f"network error: {type(e).__name__}"
            except Exception as e:
                err = f"internal: {type(e).__name__}: {e}"[:200]
            return {"error": err}
        return mcp.tool()(wrapper)
    return _wrap(_fn) if _fn is not None else _wrap


async def _get(resource_id: str, params: dict) -> dict:
    params = {"resource_id": resource_id, **params}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(BASE, params=params)
        r.raise_for_status()
    return r.json().get("result", {})


def _riding(r: dict) -> dict:
    return {
        "province": (r.get("Province") or "").split("/")[0],
        "electoral_district_name": (r.get("Electoral District Name/Nom de circonscription") or "").split("/")[0],
        "electoral_district_number": r.get("Electoral District Number/Numero de circonscription"),
        "population": r.get("Population"),
        "electors": r.get("Electors/Electeurs"),
        "valid_ballots": r.get("Valid Ballots/Bulletins valides"),
        "rejected_ballots": r.get("Rejected Ballots/Bulletins rejetes"),
        "total_ballots_cast": r.get("Total Ballots Cast/Total des bulletins deposes"),
        "voter_turnout_pct": r.get("Percentage of Voter Turnout/Pourcentage de la participation ele"),
        "elected_candidate": r.get("Elected Candidate/Candidat elu"),
    }


def _candidate(r: dict) -> dict:
    return {
        "province": (r.get("Province") or "").split("/")[0],
        "electoral_district_name": (r.get("Electoral District Name/Nom de circonscription") or "").split("/")[0],
        "electoral_district_number": r.get("Electoral District Number/Numero de circonscription"),
        "candidate": (r.get("Candidate/Candidat") or "").split("/")[0],
        "votes_obtained": r.get("Votes Obtained/Votes obtenus"),
        "vote_share_pct": r.get("Percentage of Votes Obtained /Pourcentage des votes obtenus"),
        "majority": (r.get("Majority/Majorite") or "").strip(),
        "majority_pct": (r.get("Majority Percentage/Pourcentage de majorite") or "").strip(),
    }


# ── Riding-level (Table 11) ────────────────────────────────────────────

@safe_tool
async def get_riding_result(riding_name: str, year: int = DEFAULT_YEAR,
                              limit: int = 5) -> list[dict]:
    """Full riding-level results (turnout + elected candidate) by name substring.

    riding_name: e.g. 'Toronto Centre', 'Winnipeg North', 'Yukon'. Multi-word queries
      broaden via first-token then substring-filter client-side.
    year: 2021 (default) or 2019.
    """
    tbl = ELECTIONS.get(year, ELECTIONS[DEFAULT_YEAR])
    tokens = riding_name.split()
    first_token = tokens[0] if tokens else riding_name
    d = await _get(tbl["riding"], {"q": first_token, "limit": limit * 6})
    ql = riding_name.lower()
    out = []
    for r in d.get("records", []):
        n = (r.get("Electoral District Name/Nom de circonscription") or "").lower()
        if ql in n:
            out.append(_riding(r))
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_ridings_by_province(province: str, year: int = DEFAULT_YEAR,
                                     limit: int = 50) -> list[dict]:
    """All ridings within one province (Table 11 riding-level).

    province: partial name match on the EN portion. e.g. 'Ontario', 'Quebec',
      'British Columbia', 'Newfoundland'.
    year: 2021 (default) or 2019.
    """
    tbl = ELECTIONS.get(year, ELECTIONS[DEFAULT_YEAR])
    d = await _get(tbl["riding"], {"q": province, "limit": limit})
    out = []
    for r in d.get("records", []):
        p = (r.get("Province") or "").split("/")[0]
        if province.lower() in p.lower():
            out.append(_riding(r))
    return out


@safe_tool
async def get_lowest_turnout_ridings(year: int = DEFAULT_YEAR,
                                       limit: int = 10) -> list[dict]:
    """Ridings with the lowest voter turnout in a given year.

    year: 2021 (default) or 2019.
    """
    tbl = ELECTIONS.get(year, ELECTIONS[DEFAULT_YEAR])
    d = await _get(tbl["riding"], {
        "limit": limit * 3,
        "sort": "Percentage of Voter Turnout/Pourcentage de la participation ele asc",
    })
    return [_riding(r) for r in d.get("records", [])[:limit]]


# ── Candidate-level (Table 12) ─────────────────────────────────────────

@safe_tool
async def get_candidates_in_riding(riding_name: str, year: int = DEFAULT_YEAR,
                                      limit: int = 15) -> list[dict]:
    """All candidates and their results in one riding.

    riding_name: partial name match.
    year: 2021 (default) or 2019.
    """
    tbl = ELECTIONS.get(year, ELECTIONS[DEFAULT_YEAR])
    tokens = riding_name.split()
    first_token = tokens[0] if tokens else riding_name
    d = await _get(tbl["candidate"], {"q": first_token, "limit": limit * 8})
    out = []
    for r in d.get("records", []):
        n = (r.get("Electoral District Name/Nom de circonscription") or "").split("/")[0]
        if riding_name.lower() in n.lower():
            out.append(_candidate(r))
            if len(out) >= limit:
                break
    return out


@safe_tool
async def search_candidates(query: str, year: int = DEFAULT_YEAR,
                              limit: int = 20) -> list[dict]:
    """Search all candidates by name substring.

    year: 2021 (default) or 2019.
    """
    tbl = ELECTIONS.get(year, ELECTIONS[DEFAULT_YEAR])
    d = await _get(tbl["candidate"], {"q": query, "limit": limit})
    return [_candidate(r) for r in d.get("records", [])]


# ── Party-level (Table 8) ──────────────────────────────────────────────

@safe_tool
async def get_party_totals(year: int = DEFAULT_YEAR, limit: int = 25) -> list[dict]:
    """National totals by political affiliation (valid votes) for a given year.

    year: 2021 (default) or 2019.
    """
    tbl = ELECTIONS.get(year, ELECTIONS[DEFAULT_YEAR])
    d = await _get(tbl["party"], {"limit": limit})
    return d.get("records", [])


@safe_tool
async def get_elections_stats() -> dict:
    """Row counts across the datastores for both covered elections."""
    out: dict = {"portal": "https://open.canada.ca/data/", "elections": {}}
    for year, tbl in ELECTIONS.items():
        r = await _get(tbl["riding"], {"limit": 0})
        c = await _get(tbl["candidate"], {"limit": 0})
        out["elections"][year] = {
            "ridings": r.get("total"),
            "candidates": c.get("total"),
        }
    return out


if __name__ == "__main__":
    mcp.run()
