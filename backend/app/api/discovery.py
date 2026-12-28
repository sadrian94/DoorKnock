"""Explicit local controls for public listing discovery."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from ..config import CORS_ORIGINS
from ..services import discovery_inbox as service


def local_client(request: Request):
    if (not request.client or request.client.host not in ("127.0.0.1", "::1")
            or request.headers.get("host") not in {origin.split("://")[1] for origin in CORS_ORIGINS}
            or request.headers.get("origin") not in CORS_ORIGINS
            or request.headers.get("x-doorknock-action") != "discovery"):
        raise HTTPException(403, "Use the local discovery inbox.")


router = APIRouter(prefix="/api/discovery", tags=["discovery"], dependencies=[Depends(local_client)])


class Version(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=0)


class Settings(Version):
    search: service.Search


class Run(Version):
    kind: Literal["boards", "hiringcafe", "retry"]


class Clear(Version):
    count: int = Field(ge=1)
    feedback_version: str = Field(min_length=64, max_length=64)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    key: str = Field(min_length=1, max_length=4096)
    dismiss: bool


@router.post("/inbox")
def inbox(dismissed: bool = False, offset: int = Query(0, ge=0), newest: bool = False,
          view: Literal["all", "new", "picks"] = "all"):
    return service.inbox(dismissed, offset, newest, view)


@router.post("/settings")
def settings(body: Settings):
    try:
        service.configure(body.search, body.revision)
    except service.Conflict:
        raise HTTPException(409, "Refresh before changing a search.") from None
    return service.inbox()


@router.post("/run")
async def run(body: Run):
    try:
        await service.run(body.kind, body.revision)
    except service.Conflict:
        raise HTTPException(409, "Refresh before running this search.") from None
    return service.inbox()


@router.post("/decision")
def decision(body: Decision):
    try:
        service.decision(body.key, body.dismiss)
    except service.Conflict:
        raise HTTPException(409, "This listing has changed. Refresh the inbox.") from None
    return {"ok": True}


@router.post("/clear-dismissals")
def clear(body: Clear):
    try:
        service.clear_feedback(body.revision, body.count, body.feedback_version)
    except service.Conflict:
        raise HTTPException(409, "Dismissals changed. Refresh before clearing.") from None
    return service.inbox()
