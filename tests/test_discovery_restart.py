"""Exercise the daily claim across independent Python processes with a synthetic board."""
import os
from pathlib import Path
import subprocess
import sys


def test_daily_claim_survives_process_restart(tmp_path):
    worker = """
import asyncio
import sys
from datetime import datetime, timezone
from app import clock
from app.database import init_db
from app.services import discovery_inbox as inbox

clock.local_now = clock.utc_now = lambda: datetime(2026, 1, 9, 10, tzinfo=timezone.utc)
init_db()
if sys.argv[1] == 'first':
    inbox.configure(inbox.Search(boards=[dict(key='lever:demo', company='Demo')], daily=True), 0)

async def snapshot(search, board):
    assert board.key == 'lever:demo'
    print('requested')
    return []

inbox.sources.snapshot = snapshot
print(asyncio.run(inbox.run()))
"""
    env = {**os.environ, "DOORKNOCK_DB_PATH": str(tmp_path / "isolated.db")}
    for phase, expected in [("first", ["requested", "True"]), ("restart", ["False"])]:
        result = subprocess.run([sys.executable, "-c", worker, phase], env=env, check=True,
                                cwd=Path(__file__).resolve().parents[1] / "backend",
                                capture_output=True, text=True, timeout=30)
        assert result.stdout.strip().splitlines() == expected
