from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from .. import crud
from ..config import CORS_ORIGINS
from ..services import archive_review, cadence, interview
from ..models import StageTransitionRequest, CadenceEventRequest

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


class ArchiveItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    application_id: str
    job_id: str
    status: str
    outcome: str
    closed_on: str | None
    application_version: str
    job_version: str


class ArchiveSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[ArchiveItem] = Field(min_length=1, max_length=100)


def _require_local(request: Request, action: str):
    if (not request.client or request.client.host not in ('127.0.0.1', '::1')
            or request.headers.get('host') not in {origin.split('://')[1] for origin in CORS_ORIGINS}
            or request.headers.get('origin') not in CORS_ORIGINS
            or request.headers.get('x-doorknock-action') != action):
        raise HTTPException(403, 'Use the local dashboard.')


@router.post('/applications/{application_id}/interview-prep/{event_id}')
def prepare_interview(application_id: str, event_id: str, request: Request, response: Response):
    _require_local(request, 'interview-prep')
    response.headers['Cache-Control'] = 'no-store'
    result = interview.prepare(application_id, event_id)
    if result is None:
        raise HTTPException(409, 'Interview changed or is no longer scheduled. Refresh the original record.')
    return result


def _local_review(request: Request, operation, argument):
    _require_local(request, 'archive-review')
    try:
        return operation(argument)
    except archive_review.ReviewConflict:
        raise HTTPException(409, 'Records changed or are ineligible. Nothing changed. Refresh and review again.') from None


@router.post('/archive-review')
def align_archive(request: Request, selection: ArchiveSelection):
    return _local_review(request, archive_review.archive, selection.items)


@router.post('/archive-review/{batch_id}/undo')
def undo_archive(request: Request, batch_id: str):
    return _local_review(request, archive_review.undo, batch_id)

@router.get('/applications/{application_id}/cadence')
def get_cadence(application_id: str):
    result = cadence.get_schedule(application_id)
    if result is None:
        raise HTTPException(status_code=404, detail='Application not found')
    return result

@router.post('/applications/{application_id}/cadence')
def record_cadence_event(application_id: str, req: CadenceEventRequest):
    try:
        result = cadence.record_event(application_id, **req.model_dump(mode='json'))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail='Application not found')
    return result

@router.get("/kanban")
def get_kanban():
    """Retrieve all pipeline cards grouped by stage."""
    return crud.get_kanban_board()


@router.get("/dashboard")
def get_dashboard():
    """Retrieve read-only dashboard measures and attention items."""
    return crud.get_dashboard_summary()

@router.patch("/applications/{application_id}/stage")
def transition_stage(application_id: str, req: StageTransitionRequest):
    """Move an application to a new stage."""
    to_stage = req.to_stage.lower().strip()
    outcome = req.outcome
    if to_stage == "rejected":
        to_stage = "closed"
        outcome = "rejected"

    if to_stage not in crud.KANBAN_STAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid stage '{req.to_stage}'. Allowed stages: {', '.join(crud.KANBAN_STAGES)}. Note: 'rejected' is not a valid stage, use 'closed' instead."
        )

    updated = crud.transition_application_stage(
        application_id=application_id,
        to_stage=to_stage,
        outcome=outcome,
        note=req.note
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Application not found")
    return updated

@router.get("/stale")
def get_stale_pipeline_cards(days: int = 30):
    """Retrieve applications that have been dormant for more than N days."""
    stale_apps = crud.get_stale_applications(days_dormant=days)
    return {"stale_applications": stale_apps, "count": len(stale_apps)}

@router.get("/followups")
def get_upcoming_pipeline_followups(days: int = 3):
    """Retrieve applications that need a follow-up action within N days."""
    followups = crud.get_upcoming_followups(days_ahead=days)
    return {"upcoming_followups": followups, "count": len(followups)}



@router.delete('/applications/{application_id}/timeline/{event_id}')
def delete_timeline_event(application_id: str, event_id: str):
    result = cadence.correct_timeline_event(application_id, event_id)
    if result is None:
        raise HTTPException(status_code=404, detail='Timeline event not found')
    return result


@router.post('/applications/{application_id}/timeline/{event_id}/restore')
def restore_timeline_event(application_id: str, event_id: str):
    result = cadence.correct_timeline_event(application_id, event_id, restore=True)
    if result is None:
        raise HTTPException(status_code=404, detail='Timeline event not found')
    return result
