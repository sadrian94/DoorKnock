"""Read-only local discovery. A similar listing never proves a submission."""
from collections import defaultdict
import re
import unicodedata
from urllib.parse import parse_qsl, urlsplit

from .cadence import submission_dates_for_missing
from .posting import posting_key, valid_destination


def normalized(value):
    text = unicodedata.normalize("NFKC", value or "").casefold()
    return " ".join(re.findall(r"[\w+#]+", text))


def board_identity(value):
    """Recognize public ATS aliases without treating a shared careers page as a job."""
    if not valid_destination(value):
        return None
    url = urlsplit(posting_key(value))
    if url.port not in (None, 443) or url.fragment:
        return None
    if any(k not in {"gh_src", "lever-source"} for k, _ in parse_qsl(url.query, keep_blank_values=True)):
        return None
    if url.hostname in ("job-boards.greenhouse.io", "boards.greenhouse.io"):
        match = re.fullmatch(r"/([\w-]+)/jobs/(\d+)/?", url.path)
        if match:
            return ("greenhouse", *match.groups())
    elif url.hostname in ("jobs.lever.co", "jobs.ashbyhq.com"):
        match = re.fullmatch(r"/([\w-]+)/([a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12})(?:/apply|/application)?/?", url.path)
        if match:
            return (url.hostname, match[1], match[2].lower())
    return None


def signals(job):
    company = normalized(job.get("company"))
    title = normalized(job.get("title"))
    if company and title:
        yield ("role", company, title)
    for value in (job.get("job_url"), job.get("application_url")):
        if not value or not valid_destination(value):
            continue
        yield ("url", posting_key(value))
        identity = board_identity(value)
        if identity:
            yield ("board", *identity)
        parsed = urlsplit(value)
        # Tenant and employer boundaries matter even for numeric requisitions.
        ids = [v for k, v in parse_qsl(parsed.query)
               if k.casefold() in {"requisitionid", "reqid", "jobid", "gh_jid"}]
        if parsed.hostname.endswith(".myworkdayjobs.com"):
            match = re.search(r"_(R[A-Z0-9-]*\d{3,})(?:/apply)?/?$", parsed.path, re.I)
            if match:
                ids.append(match[1])
        for identifier in ids:
            if not re.fullmatch(r"[A-Za-z0-9_-]{3,80}", identifier):
                continue
            yield ("id", parsed.hostname, identifier.casefold())
            if company:
                yield ("employer_id", company, identifier.casefold())
    source_id = (job.get("source_job_id") or "").strip()
    if company and source_id:
        yield ("employer_id", company, source_id.casefold())


class Catalog:
    def __init__(self, conn, *, descriptions=False):
        self.index = defaultdict(list)
        self.jobs = {}
        self.search_text = {}
        recovered = submission_dates_for_missing(conn)
        description = "j.job_description, j.job_brief," if descriptions else ""
        for row in conn.execute(f"""
            SELECT j.id, j.company, j.title, j.location, j.workplace_type, j.source,
                   j.job_url, j.application_url, j.source_job_id, j.status, {description}
                   a.current_stage, a.applied_date, a.id AS app_id
            FROM jobs j LEFT JOIN applications a ON a.job_id=j.id
            ORDER BY j.created_at DESC, j.id
        """):
            job = dict(row)
            job["applied_date"] = (job["applied_date"] or "").strip() or recovered.get(job["app_id"])
            if descriptions:
                self.search_text[job["id"]] = " ".join(
                    (job.get(key) or "").casefold() for key in (
                        "company", "title", "location", "workplace_type", "source", "source_job_id",
                        "job_description", "job_brief"))
                del job["job_description"], job["job_brief"]
            self.add(job["id"], job)

    def add(self, key, job):
        self.jobs[key] = job
        for signal in set(signals(job)):
            self.index[signal].append(key)

    def summary(self, key):
        job = self.jobs[key]
        return {
            "id": job.get("id"), "line": job.get("line"),
            "company": job.get("company"), "title": job.get("title"), "location": job.get("location"),
            "stage": job.get("current_stage") or job.get("status"),
            "applied_date": job.get("applied_date"),
        }

    def matches(self, candidate):
        hits = defaultdict(set)
        for signal in signals(candidate):
            for key in self.index.get(signal, []):
                if key != candidate.get("id"):
                    hits[key].add(signal[0])
        results = []
        for key, shared in hits.items():
            existing = self.jobs[key]
            reasons = []
            if "url" in shared:
                same = (existing.get("job_url") and candidate.get("job_url")
                        and posting_key(existing["job_url"]) == posting_key(candidate["job_url"]))
                reasons.append("Same listing URL" if same else "Shared application link")
            if shared & {"id", "employer_id", "board"}:
                reasons.append("Matching requisition ID")
            if "role" in shared:
                reasons.append("Same employer and title")
                left, right = normalized(existing.get("location")), normalized(candidate.get("location"))
                if left and right:
                    reasons.append("Same location" if left == right else "Different locations")
            results.append({**self.summary(key), "reasons": reasons})
        order = ["Same listing URL", "Shared application link", "Matching requisition ID", "Same employer and title"]
        return sorted(results, key=lambda r: (order.index(r["reasons"][0]), r["line"] or 0, r["id"] or ""))

    def compare(self, listings):
        results = []
        for line, listing in enumerate(listings, 1):
            if not valid_destination(listing["job_url"]):
                results.append({"line": line, "status": "invalid", "matches": []})
                continue
            matches = self.matches(listing)
            status = "new"
            if matches:
                status = "review"
                if matches[0]["reasons"][0] == "Same listing URL":
                    status = "existing" if matches[0]["id"] else "repeated"
            results.append({"line": line, "status": status, "matches": matches})
            self.add(line, {**listing, "line": line})
        return results

    def search(self, query, stage, duplicates_only, offset):
        words = query.casefold().split()
        results = []
        count = 0
        for key, text in self.search_text.items():
            summary = self.summary(key)
            if stage and summary["stage"] != stage:
                continue
            if not all(word in text for word in words):
                continue
            job = self.jobs[key]
            if duplicates_only and not any(len(self.index[s]) > 1 for s in signals(job)):
                continue
            if offset <= count < offset + 20:
                related = self.matches(job)
                results.append({**summary, "matches": related[:5], "related_count": len(related)})
            count += 1
        return {"total": count, "results": results,
                "stages": sorted({self.summary(key)["stage"] for key in self.search_text})}
