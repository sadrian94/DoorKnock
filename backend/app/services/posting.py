"""Local URL comparisons. No network requests."""
import re
from urllib.parse import urlsplit


def posting_key(url: str | None) -> str:
    """Ignore only marketing parameters. ATS identifiers and fragments are opaque."""
    base, _, fragment = (url or "").strip().partition("#")
    path, _, query = base.partition("?")
    tracking = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id"}
    kept = [part for part in query.split("&") if part.partition("=")[0].lower() not in tracking]
    return path + ("?" + "&".join(kept) if any(kept) else "") + ("#" + fragment if fragment else "")


def posting_keys(job):
    return {posting_key(value) for value in (job["job_url"], job["application_url"])
            if value and valid_destination(value)}


def valid_destination(url):
    try:
        parsed = urlsplit(url)
        # urlsplit validates port syntax and range only when the property is read.
        _ = parsed.port
        return bool(parsed.scheme == "https" and parsed.hostname and parsed.username is None
                    and not re.search(r"[\s\\\x00-\x1f\x7f]", url))
    except ValueError:
        return False
