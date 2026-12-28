"""Check public connectivity or run a due, previously enabled employer search."""
import argparse
import asyncio
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import get_db_path
from app.services import discovery_inbox as inbox, job_sources as sources


async def probe():
    # No saved criteria, candidate files or account tools are needed.
    search = inbox.Search(prompt="Data analyst jobs in the United States")
    boards = [sources.Board(key=key, company="Sample") for key in
              ("greenhouse:stripe", "lever:palantir", "ashby:openai")]
    results = await asyncio.gather(*(sources.snapshot(search, b) for b in [*boards, None]))
    return {key: (dict(error=result) if isinstance(result, str) else dict(listings=len(result)))
            for key, result in zip([b.key for b in boards] + [sources.HC], results)}


async def run_due():
    if not get_db_path().is_file():
        raise FileNotFoundError
    ran = await inbox.run()
    data = inbox.inbox(view="picks")
    return dict(ran=ran, daily=data["search"].daily, running=data["running"],
                active=data["counts"]["active"], **data["summary"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--probe", action="store_true", help="Test four public sample sources without saving")
    modes.add_argument("--run-due", action="store_true", help="Check configured employer boards only if due")
    args = parser.parse_args()
    if args.probe:
        result = asyncio.run(probe())
        print(json.dumps(result, indent=2))
        return int(any("error" in row for row in result.values()))
    try:
        result = asyncio.run(run_due())
    except (FileNotFoundError, sqlite3.Error):
        sys.exit("Open the local app and check the database before running discovery.")
    print(json.dumps(result, indent=2))
    return int(result["ran"] and result["failed_boards"] > 0)


if __name__ == "__main__":
    sys.exit(main())
