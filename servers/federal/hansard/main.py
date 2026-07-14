"""Canadian Hansard + Parliament activity MCP server.

Wraps openparliament.ca's API — the community-maintained mirror of
House of Commons proceedings that offers what the official portal
never has: **full-text search across every speech since 1994**, plus
politician profiles, bill tracking with committee/vote history, and
committee metadata.

Fills japan-gov-mcp's Diet-minutes-full-text-search analog for Canada.
"""

from __future__ import annotations

import functools
import re

import httpx
from mcp.server.fastmcp import FastMCP

BASE = "https://api.openparliament.ca"
TIMEOUT = 30.0
UA = {"User-Agent": "canada-hansard-mcp/0.1 (+github.com/OpenPublicDataMCP/OpenCanadaPublicDataMCP)"}

mcp = FastMCP("canada-hansard")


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


async def _get(path: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=UA, follow_redirects=True) as c:
        r = await c.get(f"{BASE}{path}", params={**(params or {}), "format": "json"})
        r.raise_for_status()
    return r.json()


HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip(s: str | None) -> str:
    if not s:
        return ""
    return HTML_TAG_RE.sub("", s).strip()


# ── Speeches (full-text) ──────────────────────────────────────────────

def _speech(s: dict) -> dict:
    return {
        "time": s.get("time"),
        "speaker": (s.get("attribution") or {}).get("en"),
        "url": s.get("url"),
        "document": (s.get("document_url") or ""),
        "content": _strip((s.get("content") or {}).get("en", ""))[:1200],
    }


@safe_tool
async def search_hansard_speeches(query: str, politician: str | None = None,
                                     limit: int = 15) -> list[dict]:
    """Full-text search across every House of Commons speech.

    query: full-text search terms (supports quoted phrases).
    politician: optional slug filter (e.g. 'justin-trudeau', 'pierre-poilievre').
    """
    params: dict = {"q": query, "limit": limit}
    if politician:
        params["politician"] = politician
    d = await _get("/speeches/", params)
    return [_speech(s) for s in d.get("objects", [])]


@safe_tool
async def get_speeches_from_debate(date: str, limit: int = 30) -> list[dict]:
    """Speeches from a specific Hansard sitting day.

    date: 'YYYY-MM-DD'.
    """
    d = await _get("/speeches/", {"document": f"/debates/{date.replace('-', '/')}/", "limit": limit})
    return [_speech(s) for s in d.get("objects", [])]


# ── Debates ───────────────────────────────────────────────────────────

@safe_tool
async def list_recent_debates(limit: int = 15) -> list[dict]:
    """Most recent House of Commons sitting days (Hansard debates)."""
    d = await _get("/debates/", {"limit": limit})
    return [{
        "date": r.get("date"),
        "sitting_number": r.get("number"),
        "most_frequent_word": (r.get("most_frequent_word") or {}).get("en"),
        "url": r.get("url"),
        "source_url": r.get("source_url"),
    } for r in d.get("objects", [])]


# ── Bills ─────────────────────────────────────────────────────────────

@safe_tool
async def search_bills(query: str | None = None, session: str | None = None,
                        limit: int = 15) -> list[dict]:
    """Search bills by title / number / session.

    session: e.g. '45-1' (current). Omit for all sessions.
    """
    params: dict = {"limit": limit}
    if query:
        params["q"] = query
    if session:
        params["session"] = session
    d = await _get("/bills/", params)
    return [{
        "number": b.get("number"),
        "session": b.get("session"),
        "name": (b.get("name") or {}).get("en"),
        "introduced": b.get("introduced"),
        "url": b.get("url"),
    } for b in d.get("objects", [])]


# ── Politicians ───────────────────────────────────────────────────────

@safe_tool
async def search_politicians(query: str | None = None,
                              limit: int = 15) -> list[dict]:
    """Search current Members of the House of Commons.

    query: partial name substring; leave empty to list current members.
    """
    params: dict = {"limit": limit}
    if query:
        params["q"] = query
    d = await _get("/politicians/", params)
    return [{
        "name": p.get("name"),
        "party": ((p.get("current_party") or {}).get("short_name") or {}).get("en"),
        "province": (p.get("current_riding") or {}).get("province"),
        "riding": ((p.get("current_riding") or {}).get("name") or {}).get("en"),
        "url": p.get("url"),
    } for p in d.get("objects", [])]


# ── Committees ────────────────────────────────────────────────────────

@safe_tool
async def list_committees(limit: int = 30) -> list[dict]:
    """List standing + special committees of the House of Commons."""
    d = await _get("/committees/", {"limit": limit})
    return [{
        "name": (c.get("name") or {}).get("en"),
        "short_name": (c.get("short_name") or {}).get("en"),
        "slug": c.get("slug"),
        "url": c.get("url"),
    } for c in d.get("objects", [])]


# ── Votes ─────────────────────────────────────────────────────────────

@safe_tool
async def get_recent_votes(limit: int = 15) -> list[dict]:
    """Most recent House of Commons votes."""
    d = await _get("/votes/", {"limit": limit})
    return [{
        "date": v.get("date"),
        "number": v.get("number"),
        "session": v.get("session"),
        "description": (v.get("description") or {}).get("en"),
        "bill_url": v.get("bill_url"),
        "result": v.get("result"),
    } for v in d.get("objects", [])]


@safe_tool
async def get_hansard_stats() -> dict:
    """Portal overview + reach."""
    return {
        "portal": BASE,
        "coverage": "House of Commons 1994-present (Hansard) + politicians + bills + committees",
        "source": "openparliament.ca (community mirror, MIT-licensed)",
    }


if __name__ == "__main__":
    mcp.run()
