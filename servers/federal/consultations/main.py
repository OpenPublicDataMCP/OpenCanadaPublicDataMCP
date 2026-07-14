"""Government of Canada consultations MCP server.

Wraps the canonical listing at canada.ca/en/government/system/consultations/
consultingcanadians.html — ~850+ federal public consultations, formal
comment periods, and "What We Heard" reports. There's no official JSON
API for this so we parse the DataTable-backed static HTML listing (cached
6 hours) and expose search + filter tools.

Fills japan-gov-mcp's パブリックコメント analog.
"""

from __future__ import annotations

import functools
import re
import time
from html import unescape

import httpx
from mcp.server.fastmcp import FastMCP

FEED = "https://www.canada.ca/en/government/system/consultations/consultingcanadians.html"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-consultations-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-consultations")

_CACHE: dict = {}
_CACHE_TTL = 6 * 3600  # 6 hours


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


_TR_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.DOTALL)
_TD_RE = re.compile(r"<td[^>]*>(.*?)</td>", re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _clean(html_snip: str) -> str:
    return _WS_RE.sub(" ", unescape(_TAG_RE.sub(" ", html_snip))).strip()


async def _load() -> list[dict]:
    now = time.time()
    if "d" in _CACHE and now - _CACHE["d"]["at"] < _CACHE_TTL:
        return _CACHE["d"]["records"]
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(FEED)
        r.raise_for_status()
    txt = r.text
    body_match = re.search(r"<tbody>(.*?)</tbody>", txt, re.DOTALL)
    records: list[dict] = []
    if body_match:
        body = body_match.group(1)
        for row_html in _TR_RE.findall(body):
            cells_html = _TD_RE.findall(row_html)
            if len(cells_html) < 8:
                continue
            cells = [_clean(c) for c in cells_html]
            records.append({
                "title": cells[0],
                "status": cells[1],
                "subject": cells[2],
                "date_range": cells[3],
                "start_date": cells[4],
                "end_date": cells[5],
                "organization": cells[6],
                "description": cells[7],
                "what_we_heard_report": cells[8] if len(cells) > 8 else None,
            })
    _CACHE["d"] = {"records": records, "at": now}
    return records


@safe_tool
async def search_consultations(query: str, only_open: bool = False,
                                 limit: int = 20) -> list[dict]:
    """Full-text search across every listed consultation.

    query: substring across title / description / organization / subject.
    only_open: return only 'Open' consultations (currently accepting input).
    """
    q = query.strip().lower()
    records = await _load()
    out = []
    for r in records:
        if only_open and "open" not in (r.get("status") or "").lower():
            continue
        blob = " ".join([r.get("title") or "", r.get("description") or "",
                         r.get("organization") or "", r.get("subject") or ""]).lower()
        if q in blob:
            out.append(r)
            if len(out) >= limit:
                break
    return out


@safe_tool
async def get_open_consultations(subject: str | None = None,
                                    limit: int = 30) -> list[dict]:
    """List consultations currently accepting input, optionally filtered by subject.

    subject: substring match on the Subject column (e.g. 'Health', 'Environment',
    'Transportation'). Consultations are tagged multi-subject with pipes.
    """
    records = await _load()
    out = []
    for r in records:
        if "open" not in (r.get("status") or "").lower():
            continue
        if subject and subject.lower() not in (r.get("subject") or "").lower():
            continue
        out.append(r)
        if len(out) >= limit:
            break
    return out


@safe_tool
async def get_consultations_by_organization(organization: str,
                                              limit: int = 30) -> list[dict]:
    """List consultations by owning department.

    organization: substring match on the Organization column (e.g.
    'Health Canada', 'Transport Canada', 'Statistics Canada').
    """
    records = await _load()
    q = organization.strip().lower()
    out = []
    for r in records:
        if q in (r.get("organization") or "").lower():
            out.append(r)
            if len(out) >= limit:
                break
    return out


@safe_tool
async def list_subjects() -> list[dict]:
    """List every distinct subject tag + count."""
    records = await _load()
    counts: dict[str, int] = {}
    for r in records:
        for s in (r.get("subject") or "").split("|"):
            s = s.strip()
            if s:
                counts[s] = counts.get(s, 0) + 1
    return sorted([{"subject": s, "count": c} for s, c in counts.items()],
                    key=lambda x: -x["count"])


@safe_tool
async def get_consultations_stats() -> dict:
    """Overview counts."""
    records = await _load()
    open_now = sum(1 for r in records if "open" in (r.get("status") or "").lower())
    return {
        "portal": FEED,
        "total_consultations": len(records),
        "open_now": open_now,
    }


if __name__ == "__main__":
    mcp.run()
