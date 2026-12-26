"""Local checks and explicit, interactive Windows assistant startup."""
import re
import subprocess
import sys
from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ..config import BASE_DIR, CORS_ORIGINS
from ..services import readiness, submission

router = APIRouter(prefix="/api/jobs", tags=["assistant"])
_lock = Lock()
_active = None
_REF = r"^v[0-9]{3,12}:[0-9a-f]{64}$"


class Launch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    channel: Literal["chrome", "msedge"]
    us_job: StrictBool = False
    resume: str | None = Field(default=None, pattern=_REF)
    cover_letter: str | None = Field(default=None, pattern=_REF)


def _local(request):
    return bool(request.client and request.client.host in ("127.0.0.1", "::1")
                and request.headers.get("host") in {origin.split("://")[1] for origin in CORS_ORIGINS})


def _supported():
    return sys.platform == "win32" and hasattr(subprocess, "CREATE_NEW_CONSOLE")


def _check(job_id):
    result = readiness.check(job_id)
    if result is None:
        raise HTTPException(404, "Job not found.")
    return result


@router.get("/{job_id}/readiness")
def review(job_id: str, request: Request, response: Response):
    if not _local(request):
        raise HTTPException(403, "Use the local DoorKnock dashboard.")
    response.headers["Cache-Control"] = "no-store"
    return {**_check(job_id), "desktop": _supported()}


def _open_console(arguments):
    # No shell, user-provided command, URL, context file, or executable path.
    return subprocess.Popen(
        [sys.executable, "-m", "backend.app.apply", *arguments],
        cwd=BASE_DIR, creationflags=subprocess.CREATE_NEW_CONSOLE,
    )


@router.post("/{job_id}/assistant", status_code=202)
def start(job_id: str, payload: Launch, request: Request):
    global _active
    if (not _local(request) or request.headers.get("origin") not in CORS_ORIGINS
            or request.headers.get("x-doorknock-action") != "prepare"
            or request.headers.get("content-type", "").split(";")[0] != "application/json"):
        raise HTTPException(403, "Launch from the local DoorKnock dashboard.")
    if not _supported():
        raise HTTPException(501, "Use the terminal command on this device.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", job_id):
        raise HTTPException(400, "Invalid job ID.")
    if _check(job_id)["profile"] is None:
        raise HTTPException(409, "Check the local profile before launching.")
    arguments = ["--job-id", job_id, "--channel", payload.channel]
    if payload.us_job:
        arguments.extend(["--country", "US"])
    for kind in ("resume", "cover_letter"):
        ref = getattr(payload, kind)
        if ref is not None:
            try:
                submission.selected_publication(job_id, kind, ref)
            except ValueError as exc:
                raise HTTPException(409, "Recheck and select the published documents again.") from exc
            arguments.extend(["--" + kind.replace("_", "-") + "-ref", ref])
    with _lock:
        if _active is not None and _active.poll() is None:
            raise HTTPException(409, "An assistant is already running. Check its window or exit it first.")
        try:
            _active = _open_console(arguments)
        except OSError as exc:
            raise HTTPException(503, "Could not open the local assistant. Use the terminal command.") from exc
    return {"status": "started"}
