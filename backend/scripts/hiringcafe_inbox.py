"""Bridge public HiringCafe display results into a separate local Inbox source."""
import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import clock
from app.database import get_db
from app.services import discovery_inbox as inbox, job_sources as sources
from app.services.posting import posting_key


def preview(payload):
    rows = payload.get("jobs") if isinstance(payload, dict) else payload
    if not isinstance(rows, list) or not 1 <= len(rows) <= 20:
        raise ValueError
    if isinstance(payload, dict) and payload.get("count", len(rows)) != len(rows):
        raise ValueError
    results = {}
    for row in rows:
        item = sources._listing(sources.HC, row, "")
        url = urlsplit(item["job_url"])
        if not url.path.startswith("/job/") or not url.path[5:].strip("/"):
            raise ValueError
        results.setdefault(posting_key(item["job_url"]), item)
    return list(results.values())


def replace(leads):
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        if leads:
            inbox._replace(db, sources.CONNECTED, leads, clock.utc_now().isoformat())
        else:
            db.execute("DELETE FROM discovery_sources WHERE source=?", (sources.CONNECTED,))
        db.commit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--replace-inbox", action="store_true", help="Replace only the ChatGPT snapshot")
    operation.add_argument("--clear", action="store_true", help="Remove only the ChatGPT snapshot")
    args = parser.parse_args()
    if args.clear:
        replace([])
        print("Cleared ChatGPT snapshot.")
        return
    try:
        raw = sys.stdin.buffer.read(512001)
        if len(raw) > 512000:
            raise ValueError
        leads = preview(json.loads(raw.decode("utf-8-sig")))
    except (ValueError, AttributeError, TypeError, KeyError, RecursionError):
        parser.error("Expected 1–20 public HiringCafe display results with original job links. Nothing written.")
    if args.replace_inbox:
        replace(leads)
    print(json.dumps({"replaced": args.replace_inbox, "count": len(leads),
                      "roles": [[j["company"], j["title"]] for j in leads]}))


if __name__ == "__main__":
    main()
