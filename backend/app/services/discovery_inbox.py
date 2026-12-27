"""Local discovery preferences, scheduler and reversible triage. Never writes to jobs."""
import asyncio
from hashlib import sha256
from collections import Counter
from datetime import timedelta
import json
import logging
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .. import clock
from ..database import get_db
from . import job_sources as sources
from . import discovery_review as review
from .discovery import Catalog, normalized
from .posting import posting_key


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    prompt: str = Field(default="", max_length=500)
    boards: list[sources.Board] = Field(default_factory=list, max_length=12)
    titles: str = Field(default="", max_length=250)
    locations: str = Field(default="", max_length=250)
    industries: str = Field(default="", max_length=250)
    exclude: str = Field(default="", max_length=250)
    modes: str = Field(default="", max_length=80)
    minimum: int = Field(default=0, ge=0, le=10_000_000)
    daily: bool = False
    hour: int = Field(default=8, ge=0, le=23)
    personalize: bool = False
    use_profile: bool = False
    local_or_remote: bool = False
    remote_state: str = Field(default="", max_length=2)

    @model_validator(mode="after")
    def check(self):
        if len(set(b.key for b in self.boards)) != len(self.boards):
            raise ValueError("Duplicate board")
        if self.daily and not self.boards:
            raise ValueError("Schedule requires a board")
        if not set(_terms(self.modes)).issubset({"remote", "onsite", "hybrid"}):
            raise ValueError("Invalid work mode")
        self.remote_state = self.remote_state.upper()
        if self.remote_state and self.remote_state not in review.STATES:
            raise ValueError("Invalid US state")
        if self.local_or_remote and (not _terms(self.locations) or not self.remote_state):
            raise ValueError("Choose local cities and a remote work state")
        return self


class Conflict(Exception):
    pass


def _terms(s):
    return [normalized(t) for t in s.split(",") if normalized(t)]


def _settings(db):
    row = db.execute("SELECT * FROM discovery_search WHERE id=1").fetchone()
    if not row:
        return Search(), 0, {}
    return Search.model_validate_json(row["preferences"]), row["revision"], dict(row)


def configure(search, revision):
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        old, current, state = _settings(db)
        if revision != current:
            raise Conflict
        if old == search:
            return
        # Queries and board identity define a snapshot. Filters operate on it locally.
        keep = {b.key for b in search.boards if b in old.boards} | {sources.CONNECTED}
        if search.prompt and search.prompt == old.prompt:
            keep.add(sources.HC)
        for row in db.execute("SELECT source FROM discovery_sources").fetchall():
            if row["source"] not in keep:
                db.execute("DELETE FROM discovery_sources WHERE source=?", (row["source"],))
        if state.get("lease_until") and state["lease_until"] > clock.utc_now().isoformat():
            raise Conflict
        db.execute("""INSERT OR REPLACE INTO discovery_search(id,preferences,revision,attempted_day)
                      VALUES(1,?,?,?)""", (search.model_dump_json(), current + 1, state.get("attempted_day")))
        db.commit()


def _replace(db, source, listings, now):
    error = listings if isinstance(listings, str) else None
    db.execute("""INSERT INTO discovery_sources(source,checked_at,error) VALUES(?,?,?)
                  ON CONFLICT(source) DO UPDATE SET checked_at=excluded.checked_at,error=excluded.error""",
               (source, now, error))
    if error:
        return
    db.execute("UPDATE discovery_sources SET success_at=? WHERE source=?", (now, source))
    first = dict(db.execute("SELECT url_key,first_seen FROM discovery_leads WHERE source=?", (source,)))
    db.execute("DELETE FROM discovery_leads WHERE source=?", (source,))
    for lead in listings:
        key = posting_key(lead["job_url"])
        db.execute("INSERT OR IGNORE INTO discovery_leads VALUES(?,?,?,?)",
                   (source, key, first.get(key, now), json.dumps(lead)))


async def run(kind="daily", revision=None):
    """Claim one local calendar day across processes. Never hold a write lock during I/O."""
    scheduled = kind == "daily"
    now = clock.utc_now()
    local = clock.local_now()
    day = local.date().isoformat()
    with get_db() as db:
        if scheduled:
            saved, _, state = _settings(db)
            if not saved.daily or local.hour < saved.hour or state.get("attempted_day") == day:
                return False
        db.execute("BEGIN IMMEDIATE")
        search, current, row = _settings(db)
        if scheduled:
            if not search.daily or local.hour < search.hour or row.get("attempted_day") == day:
                return False
        elif revision != current:
            raise Conflict
        if row.get("lease_until") and row["lease_until"] > now.isoformat():
            if scheduled:
                return False
            raise Conflict
        if kind == "hiringcafe":
            if not search.prompt:
                raise Conflict
            targets = {sources.HC: None}
        else:
            targets = {b.key: b for b in search.boards}
        if not targets:
            raise Conflict
        lease = str(uuid4())
        attempted = day if scheduled or (kind == "boards" and local.hour >= search.hour) else row.get("attempted_day")
        db.execute("UPDATE discovery_search SET lease=?,lease_until=?,attempted_day=? WHERE id=1",
                   (lease, (now + timedelta(minutes=4)).isoformat(), attempted))
        db.commit()

    limit = asyncio.Semaphore(3)

    async def fetch(board):
        async with limit:
            return await sources.snapshot(search, board)

    try:
        results = await asyncio.gather(*(fetch(board) for board in targets.values()))
        with get_db() as db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM discovery_search WHERE lease=?", (lease,)).fetchone():
                raise Conflict
            stamp = clock.utc_now().isoformat()
            for key, leads in zip(targets, results):
                _replace(db, key, leads, stamp)
            db.commit()
        return True
    finally:
        with get_db() as db:
            db.execute("UPDATE discovery_search SET lease=NULL,lease_until=NULL WHERE lease=?", (lease,))
            db.commit()


async def scheduler():
    while True:
        try:
            await run()
        except Exception:
            logging.getLogger(__name__).warning("Daily board check interrupted")
        await asyncio.sleep(60)


def decision(key, dismiss):
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        if dismiss:
            row = db.execute("SELECT listing FROM discovery_leads WHERE url_key=?", (key,)).fetchone()
            if not row:
                raise Conflict
            db.execute("INSERT OR IGNORE INTO discovery_dismissals VALUES(?,?,?)",
                       (key, json.loads(row[0])["company"], clock.utc_now().isoformat()))
        else:
            db.execute("DELETE FROM discovery_dismissals WHERE url_key=?", (key,))
        db.commit()


def _feedback_version(db):
    rows = db.execute("SELECT url_key,company,dismissed_at FROM discovery_dismissals ORDER BY url_key")
    return sha256(json.dumps([tuple(r) for r in rows]).encode()).hexdigest()


def clear_feedback(revision, count, version):
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        if (_settings(db)[1] != revision or _feedback_version(db) != version
                or db.execute("SELECT count(*) FROM discovery_dismissals").fetchone()[0] != count):
            raise Conflict
        db.execute("DELETE FROM discovery_dismissals")
        db.commit()


def _matches(text, terms):
    value = " " + normalized(text) + " "
    return any(" " + term + " " in value for term in terms)


def _rank(job, search, history):
    title, where = job["title"], job["location"]
    titles, locations, modes = map(_terms, (search.titles, search.locations, search.modes))
    if titles and not _matches(title, titles) or _matches(title, _terms(search.exclude)):
        return None
    reasons, unknown = [], []
    if titles:
        reasons.append("Title matches")
    if search.industries:
        if not job["industry"]:
            unknown.append("industry")
        elif not _matches(job["industry"], _terms(search.industries)):
            return None
        else:
            reasons.append("Industry matches")
    remote = job["workplace"] == "remote"
    if locations and not (remote and search.local_or_remote):
        if not where:
            unknown.append("location")
        elif not _matches(where, locations):
            return None
        else:
            reasons.append("Location matches")
    if modes and not search.local_or_remote:
        if not job["workplace"]:
            unknown.append("work mode")
        elif job["workplace"] not in modes:
            return None
        else:
            reasons.append("Work mode matches")
    if search.minimum:
        if job["maximum"] is not None and job["maximum"] < search.minimum:
            return None
        if (job["minimum"] or 0) >= search.minimum:
            reasons.append("Meets minimum pay")
        elif job["maximum"]:
            reasons.append("Range reaches minimum")
        else:
            unknown.append("annual USD pay")
    preference = history[normalized(job["company"])] if search.personalize else 0
    if preference:
        reasons.append("More saves at this employer" if preference > 0 else "More dismissals at this employer")
    if unknown:
        reasons.append("Check " + ", ".join(unknown))
    return -len(unknown), max(-2, min(2, preference)), reasons


def inbox(dismissed=False, offset=0, newest=False):
    with get_db() as db:
        db.execute("BEGIN")
        search, revision, row = _settings(db)
        prefs = review.profile_terms(search.use_profile)
        now = clock.local_now()
        catalog = Catalog(db)
        hidden = dict(db.execute("SELECT url_key,company FROM discovery_dismissals"))
        history = Counter(normalized(job["company"]) for job in catalog.jobs.values())
        history.subtract(normalized(company) for company in hidden.values())
        suggested = {}
        for job in catalog.jobs.values():
            for url in (job["job_url"], job["application_url"]):
                key = sources.board_key(url)
                if key and job["company"] and key not in suggested:
                    suggested[key] = dict(key=key, company=job["company"][:120], industry="")
        boards = {b.key: b for b in search.boards}
        checks = [dict(r) for r in db.execute("""SELECT s.*,count(l.url_key) AS count FROM discovery_sources s
                   LEFT JOIN discovery_leads l ON l.source=s.source GROUP BY s.source ORDER BY s.source""")]
        ranked, seen = [], set()
        counts = dict(tracked=0, filtered=0, dismissed=0, active=0)
        for r in db.execute("""SELECT l.*,s.error,s.success_at,
                               min(l.first_seen) OVER (PARTITION BY l.url_key) AS earliest
                               FROM discovery_leads l JOIN discovery_sources s USING(source)
                               ORDER BY s.error IS NOT NULL, s.success_at DESC, l.source, l.url_key"""):
            key = r["url_key"]
            if key in seen:
                continue
            seen.add(key)
            lead = json.loads(r["listing"])
            if any(catalog.jobs[i]["job_url"] and posting_key(catalog.jobs[i]["job_url"]) == key
                   for i in catalog.index.get(("url", key), [])):
                counts["tracked"] += 1
                continue
            board = boards.get(r["source"])
            lead["industry"] = board.industry if board else ""
            rank = _rank(lead, search, history)
            if key in hidden:
                counts["dismissed"] += 1
                if not dismissed:
                    continue
            elif rank is None:
                counts["filtered"] += 1
                continue
            else:
                counts["active"] += 1
                if dismissed:
                    continue
            known, feedback, reasons = rank or (0, 0, [])
            lead.update(key=key, source=r["source"], first_seen=r["earliest"], stale=bool(r["error"]),
                        reasons=reasons)
            lead["success_at"] = r["success_at"]
            lead["check_mode"] = bool((search.modes or search.local_or_remote or search.remote_state)
                                      and not lead["workplace"])
            lead["remote_status"] = review.remote_status(lead, search.remote_state)
            points, freshness = review.score(lead, search, prefs, now)
            lead.pop("requirements", None)
            rank_key = (not lead["stale"], not lead["old_snapshot"],
                        lead["remote_status"] != "restricted", lead["remote_status"] != "review",
                        known, points, feedback, freshness, r["earliest"])
            ranked.append((rank_key, lead))
        ranked.sort(key=lambda pair: pair[0], reverse=True)
        groups = review.highlights(ranked, catalog, dismissed)
        if newest:
            # Preserve the same picks. Use posting day, keeping missing and future dates last.
            ranked.sort(key=lambda pair: review.posting_order(pair[1]["age_days"]), reverse=True)
        if offset >= len(ranked):
            offset = 0
        items = [lead for _, lead in ranked[offset:offset+20]]
        for lead in items:
            related = groups[lead["group"]]
            lead["similar"] = len(related) - 1
            lead["alternatives"] = [dict(source=x["source"], location=x["location"],
                                         job_url=x["job_url"]) for x in related if x is not lead][:5]
            lead["matches"] = catalog.matches(lead)[:5]
        for lead in items:
            lead.pop("group")
        return dict(search=search, revision=revision, checks=checks, counts=counts, items=items, feedback=len(hidden),
                    profile_available=bool(prefs), states=review.STATES, feedback_version=_feedback_version(db),
                    timezone=clock.get_time_settings()["timezone"], offset=offset, newest=newest,
                    running=(row.get("lease_until") or "") > clock.utc_now().isoformat(),
                    suggestions=[b for k, b in suggested.items() if k not in boards][:12])
