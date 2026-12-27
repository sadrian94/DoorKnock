"""Public board snapshots. Only fixed API hosts receive requests, never listing URLs."""
import asyncio
import json
import math
import re
import zlib
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup
from fastapi import HTTPException
import httpx
from pydantic import BaseModel, ConfigDict, Field

from . import ingestion
from .posting import valid_destination

HC = "HiringCafe"
CONNECTED = "HiringCafe via ChatGPT"
HOSTS = {
    "boards.greenhouse.io": "greenhouse", "job-boards.greenhouse.io": "greenhouse",
    "jobs.lever.co": "lever", "jobs.ashbyhq.com": "ashby",
}
ENDPOINTS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}?includeCompensation=true",
}


class Board(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    key: str = Field(pattern=r'^(greenhouse|ashby|lever):[A-Za-z0-9][A-Za-z0-9_-]{0,79}$')
    company: str = Field(min_length=1, max_length=120)
    industry: str = Field(default="", max_length=80)


def board_key(url):
    if not url or not valid_destination(url):
        return None
    parts = urlsplit(url)
    provider = HOSTS.get(parts.hostname)
    slug = parts.path.strip("/").split("/")[0]
    if provider == "greenhouse" and slug == "embed":
        slug = parse_qs(parts.query).get("for", [""])[0]
    if provider and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", slug) and slug != "embed":
        return f"{provider}:{slug}"


def _decode(raw, content_type, payload):
    if payload and content_type.split(";")[0].strip().lower() == "text/event-stream":
        for event in raw.decode("utf-8-sig").replace("\r\n", "\n").split("\n\n"):
            lines = [line[5:].lstrip() for line in event.splitlines() if line.startswith("data:")]
            if lines:
                reply = json.loads("\n".join(lines))
                if reply.get("id") == payload["id"]:
                    return reply
        raise ValueError("Incomplete stream")
    return json.loads(raw)


async def _request(url, payload=None):
    target = ingestion._normalize_fetch_url(url)
    addresses = await ingestion._resolve_public_addresses(target.host, 443)
    headers = {"Accept": "application/json, text/event-stream" if payload else "application/json"}
    async with ingestion._create_fetch_client(target, addresses, headers) as client:
        async with client.stream("POST" if payload else "GET", url, json=payload) as response:
            response.raise_for_status()
            raw = await ingestion._read_limited_response(response)
            return _decode(raw, response.headers.get("content-type", ""), payload)


def _text(value, limit=300):
    return value.strip()[:limit] if isinstance(value, str) else ""


def _salary(item, provider):
    if provider == "ashby":
        comp = item.get("compensation") or {}
        tiers = comp.get("summaryComponents") or []
        if not tiers:
            tiers = [part for tier in comp.get("compensationTiers", []) for part in tier.get("components", [])]
        offers = [part for part in tiers if part.get("compensationType") == "Salary"
                  and part.get("interval") == "1 YEAR" and part.get("currencyCode") == "USD"]
        low, high = [o.get("minValue") for o in offers], [o.get("maxValue") for o in offers]
    else:
        pay = item.get("compensation" if provider == HC else "salaryRange") or {}
        unit = _text(pay.get("frequency") or pay.get("interval")).lower()
        if pay.get("currency") != "USD" or unit not in ("yearly", "year", "per-year", "annual"):
            return None, None
        low, high = [pay.get("minimum", pay.get("min"))], [pay.get("maximum", pay.get("max"))]
    def amounts(values):
        return [n for n in values if type(n) in (int, float) and 0 < n < 100_000_000 and math.isfinite(n)]
    return min(amounts(low), default=None), max(amounts(high), default=None)


def _lever_text(item):
    parts = [_text(item.get("descriptionPlain"), 30000)]
    for section in item.get("lists") or []:
        parts.append(_text(section.get("text")))
        parts.append(BeautifulSoup(_text(section.get("content"), 50000), "html.parser").get_text("\n", strip=True))
    parts.append(_text(item.get("additionalPlain"), 30000))
    return "\n\n".join(filter(None, parts))


def _listing(provider, item, company):
    title = _text(item.get("text" if provider == "lever" else "title"))
    description = ""
    if provider == "greenhouse":
        url = item.get("absolute_url")
        location = (item.get("location") or {}).get("name")
    elif provider == "lever":
        url = item.get("hostedUrl")
        location = (item.get("categories") or {}).get("location")
        description = _lever_text(item)
    elif provider == "ashby":
        url, location = item.get("jobUrl"), item.get("location")
        description = _text(item.get("descriptionPlain"), 50000)
    else:
        url, location = item.get("applyUrl"), item.get("location")
        company = _text(item.get("company"))
    if (not company or not title or not isinstance(url, str) or len(url) > 4096
            or not valid_destination(url) or urlsplit(url).port not in (None, 443)):
        raise ValueError("Invalid posting")
    host = urlsplit(url).hostname
    if provider == HC and host not in ("hiringcafe.com", "www.hiringcafe.com"):
        raise ValueError("Unexpected HiringCafe link")
    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host) or host.endswith((".local", ".localhost", ".internal")):
        raise ValueError("Invalid listing host")
    mode = _text(item.get("workplaceType")).lower().replace("-", "")
    if provider == "greenhouse" and re.match(r"^remote(?:$|[ ,:/-])", _text(location), re.I):
        mode = "remote"
    low, high = _salary(item, provider)
    return dict(job_url=url, company=company, title=title, location=_text(location),
                workplace=mode if mode in ("remote", "onsite", "hybrid") else "",
                minimum=low, maximum=high, description=description if len(description) <= 30000 else "",
                requirements=_text(item.get("requirementsSummary"), 3000) if provider == HC else "",
                level=_text(item.get("seniorityLevel"), 50) if provider == HC else "",
                published=_text(item.get("publishedAt") or item.get("datePosted") or item.get("first_published"), 40))


async def fetch_board(board: Board):
    provider, slug = board.key.split(":")
    payload = await _request(ENDPOINTS[provider].format(slug))
    rows = payload if provider == "lever" else payload["jobs"]
    if provider == "greenhouse" and payload.get("meta", {}).get("total", len(rows)) != len(rows):
        raise ValueError("Incomplete board")
    if not isinstance(rows, list):
        raise ValueError("Invalid board")
    if provider == "ashby" and any(type(row.get("isListed")) is not bool for row in rows):
        raise ValueError("Unknown listing status")
    return [_listing(provider, row, board.company) for row in rows
            if provider != "ashby" or row.get("isListed") is True]


async def hiringcafe(prompt):
    """One interactive MCP search and its companion results call. No account tools."""
    async def call(number, name, arguments):
        reply = await _request("https://hiringcafe.com/api/chatgpt/mcp", {
            "jsonrpc": "2.0", "id": number, "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        })
        result = reply["result"]
        if result.get("isError") or reply.get("id") != number:
            raise ValueError("Search failed")
        return result["structuredContent"]

    results = await call(1, "search_hiringcafe_jobs", {"prompt": prompt, "limit": 20})
    jobs = results["jobs"]
    if not isinstance(jobs, list) or len(jobs) > 20 or results.get("count") != len(jobs):
        raise ValueError("Unexpected search results")
    if not jobs:
        return []
    ids = [job["id"] for job in jobs]
    context = {k: results[k] for k in ("search_request", "search_summary", "suggested_filters",
               "full_results_url", "active_filters", "total_matches") if results.get(k) is not None}
    rendered = await call(2, "render_hiringcafe_job_results", {"job_ids": ids, **context})
    if [job["id"] for job in rendered["jobs"]] != ids:
        raise ValueError("Incomplete results")
    return [_listing(HC, row, "") for row in rendered["jobs"]]


async def snapshot(search, board):
    try:
        async with asyncio.timeout(32):
            return await (fetch_board(board) if board else hiringcafe(search.prompt))
    except (TimeoutError, httpx.TimeoutException):
        return "Timed out. Retry this source later."
    except httpx.HTTPStatusError as ex:
        code = ex.response.status_code
        if code == 429:
            return "Rate limited. Wait before retrying."
        return f"Source returned HTTP {code}. Check the board or service status."
    except HTTPException as ex:
        if "size limit" in str(ex.detail):
            return "Listing feed exceeds the response size limit."
        return "Could not resolve a public source address."
    except (httpx.HTTPError, OSError):
        return "Connection failed. Check network access to this source."
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError, zlib.error):
        return "Incomplete or unexpected source response."
