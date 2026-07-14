"""Parliament of Canada MCP server.

Wraps two authoritative public XML feeds — no auth:
- Members of Parliament: https://www.ourcommons.ca/Members/en/search/xml
- Bills (LEGISinfo): https://www.parl.ca/legisinfo/en/bills/xml

Covers 1,233 historical + current MPs and every bill in every
parliament session.
"""

from __future__ import annotations

import functools
import re
import xml.etree.ElementTree as ET

import httpx
from mcp.server.fastmcp import FastMCP

MEMBERS_URL = "https://www.ourcommons.ca/Members/en/search/xml"
BILLS_URL = "https://www.parl.ca/legisinfo/en/bills/xml"
TIMEOUT = 30.0
UA = {"User-Agent": "parl-canada-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("parl-canada")

_CACHE: dict = {"members_xml": None, "members_fetched": 0.0,
                 "bills_xml": {}, "bills_fetched": {}}
_CACHE_TTL = 3600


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


def _strip_ns(text: str) -> str:
    text = re.sub(r'\sxmlns(:\w+)?="[^"]+"', "", text)
    # Strip attributes that use a prefix (e.g. xsi:nil="true") since the
    # prefix is no longer bound after namespace declarations are gone.
    text = re.sub(r'\s\w+:\w+="[^"]*"', "", text)
    return text


async def _fetch_members() -> ET.Element:
    import time
    now = time.time()
    if _CACHE["members_xml"] is not None and now - _CACHE["members_fetched"] < _CACHE_TTL:
        return _CACHE["members_xml"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(MEMBERS_URL, params={"parliament": "all"})
        r.raise_for_status()
    root = ET.fromstring(_strip_ns(r.text))
    _CACHE["members_xml"] = root
    _CACHE["members_fetched"] = now
    return root


async def _fetch_bills(parliament: int) -> ET.Element:
    import time
    key = str(parliament)
    now = time.time()
    if key in _CACHE["bills_xml"] and now - _CACHE["bills_fetched"].get(key, 0) < _CACHE_TTL:
        return _CACHE["bills_xml"][key]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA) as c:
        r = await c.get(BILLS_URL, params={"parliament": parliament})
        r.raise_for_status()
    root = ET.fromstring(_strip_ns(r.text))
    _CACHE["bills_xml"][key] = root
    _CACHE["bills_fetched"][key] = now
    return root


def _mp(member: ET.Element) -> dict:
    def t(tag):
        e = member.find(tag)
        return e.text if e is not None and e.text else None
    return {
        "person_id": t("PersonId"),
        "first_name": t("PersonOfficialFirstName"),
        "last_name": t("PersonOfficialLastName"),
        "constituency": t("ConstituencyName"),
        "province": t("ConstituencyProvinceTerritoryName"),
        "party": t("CaucusShortName"),
        "from_date": t("FromDateTime"),
        "to_date": t("ToDateTime"),
        "is_current": t("ToDateTime") is None,
    }


def _bill(bill: ET.Element) -> dict:
    def t(tag):
        e = bill.find(tag)
        return e.text if e is not None and e.text else None
    return {
        "id": t("BillId"),
        "number": t("BillNumberFormatted"),
        "title_en": t("LongTitleEn"),
        "sponsor": t("SponsorEn"),
        "type": t("BillTypeEn"),
        "status": t("CurrentStatusEn"),
        "latest_stage": t("LatestCompletedMajorStageEn"),
        "session": t("ParlSessionCode"),
        "parliament": t("ParliamentNumber"),
        "royal_assent_date": t("ReceivedRoyalAssentDateTime"),
        "latest_activity": t("LatestActivityEn"),
        "latest_activity_date": t("LatestActivityDateTime"),
    }


# ── MPs ──────────────────────────────────────────────────────────────────

@safe_tool
async def search_mps(name: str | None = None,
                     party: str | None = None,
                     province: str | None = None,
                     current_only: bool = True,
                     limit: int = 15) -> list[dict]:
    """Search Members of Parliament by name / party / province.

    party: full or partial name ('Liberal', 'Conservative', 'NDP', 'Bloc',
      'Green', 'Independent').
    province: full name ('Alberta', 'Ontario', 'Quebec', etc).
    current_only: if True (default), only MPs currently seated.
    """
    root = await _fetch_members()
    out = []
    for m in root:
        mp = _mp(m)
        if current_only and not mp["is_current"]:
            continue
        if name and name.strip().lower() not in (
                (mp["first_name"] or "") + " " + (mp["last_name"] or "")).lower():
            continue
        if party and party.strip().lower() not in (mp["party"] or "").lower():
            continue
        if province and province.strip().lower() not in (mp["province"] or "").lower():
            continue
        out.append(mp)
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_mp(person_id: str) -> dict:
    """Full record for one MP by PersonId."""
    root = await _fetch_members()
    for m in root:
        if (m.findtext("PersonId") or "") == str(person_id):
            return _mp(m)
    return {"error": f"no MP for PersonId '{person_id}'"}


@safe_tool
async def count_mps_by_party(current_only: bool = True) -> dict:
    """Count MPs per party (currently seated by default). House composition snapshot."""
    root = await _fetch_members()
    counts: dict[str, int] = {}
    for m in root:
        mp = _mp(m)
        if current_only and not mp["is_current"]:
            continue
        party = mp["party"] or "Unknown"
        counts[party] = counts.get(party, 0) + 1
    return dict(sorted(counts.items(), key=lambda x: -x[1]))


@safe_tool
async def count_mps_by_province(current_only: bool = True) -> dict:
    """Count MPs per province/territory."""
    root = await _fetch_members()
    counts: dict[str, int] = {}
    for m in root:
        mp = _mp(m)
        if current_only and not mp["is_current"]:
            continue
        prov = mp["province"] or "Unknown"
        counts[prov] = counts.get(prov, 0) + 1
    return dict(sorted(counts.items(), key=lambda x: -x[1]))


# ── Bills ────────────────────────────────────────────────────────────────

@safe_tool
async def search_bills(parliament: int = 45,
                        query: str | None = None,
                        status: str | None = None,
                        limit: int = 15) -> list[dict]:
    """Search bills in a given parliament session.

    parliament: parliament number (45 = current as of 2026, 44 previous, …).
    query: substring in bill title or number.
    status: substring in current status (e.g. 'Royal Assent', 'First reading').
    """
    root = await _fetch_bills(parliament)
    out = []
    for b in root:
        bill = _bill(b)
        if query:
            q = query.strip().lower()
            hay = (bill["title_en"] or "").lower() + " " + (bill["number"] or "").lower()
            if q not in hay:
                continue
        if status and status.strip().lower() not in (bill["status"] or "").lower():
            continue
        out.append(bill)
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_bill(number: str, parliament: int = 45) -> dict:
    """Fetch a bill by its formatted number (e.g. 'C-1', 'S-1', 'C-59')."""
    root = await _fetch_bills(parliament)
    number = number.strip().upper()
    for b in root:
        if (b.findtext("BillNumberFormatted") or "").upper() == number:
            return _bill(b)
    return {"error": f"no bill '{number}' in parliament {parliament}"}


@safe_tool
async def list_recent_bills(parliament: int = 45, limit: int = 15) -> list[dict]:
    """Most-recently-active bills in a parliament session."""
    root = await _fetch_bills(parliament)
    bills = [_bill(b) for b in root]
    bills.sort(key=lambda x: x.get("latest_activity_date") or "", reverse=True)
    return bills[:limit]


@safe_tool
async def get_parl_stats(parliament: int = 45) -> dict:
    """Overall counts for a parliament session."""
    root = await _fetch_bills(parliament)
    members = await _fetch_members()
    current_mps = sum(1 for m in members if not m.findtext("ToDateTime"))
    return {
        "parliament": parliament,
        "total_bills_this_parliament": len(list(root)),
        "current_mps": current_mps,
        "all_time_mps_in_feed": len(list(members)),
    }


if __name__ == "__main__":
    mcp.run()
