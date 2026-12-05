from fastapi import APIRouter, Depends, HTTPException, status

from backend.core.security import AuthenticatedUser, get_current_user
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.incident import (
    IncidentAttachRequest,
    IncidentCreateRequest,
    IncidentDetailResponse,
    IncidentReportResponse,
)
from backend.services.risk_engine.incidents import (
    build_incident_detail_from_record,
    generate_incident_report,
    recompute_and_persist_incident,
)

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


@router.post("", response_model=dict)
async def create_incident(
    payload: IncidentCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    try:
        inc = await repo.create_incident(user, payload.title)
        for aid in payload.analysis_ids:
            await repo.attach_analysis_to_incident(user, inc["id"], aid)
        detail = await recompute_and_persist_incident(user, inc["id"])
        return {"incident": detail.model_dump() if detail else inc}
    except SupabaseRLSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("", response_model=dict)
async def list_incidents(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    try:
        return {"incidents": await repo.list_incidents(user)}
    except SupabaseRLSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/{incident_id}", response_model=IncidentDetailResponse)
async def get_incident(
    incident_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> IncidentDetailResponse:
    record = await repo.get_incident_with_analyses(user, incident_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return build_incident_detail_from_record(record)


@router.post("/{incident_id}/analyses", response_model=IncidentDetailResponse)
async def attach_analysis(
    incident_id: str,
    payload: IncidentAttachRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> IncidentDetailResponse:
    try:
        await repo.attach_analysis_to_incident(user, incident_id, payload.analysis_id)
        detail = await recompute_and_persist_incident(user, incident_id)
    except SupabaseRLSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return detail


@router.get("/{incident_id}/report", response_model=IncidentReportResponse)
async def get_incident_report(
    incident_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> IncidentReportResponse:
    record = await repo.get_incident_with_analyses(user, incident_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return generate_incident_report(build_incident_detail_from_record(record))


@router.delete("/{incident_id}", response_model=dict)
async def delete_incident(
    incident_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    deleted = await repo.delete_incident(user, incident_id)
    return {"deleted": deleted, "incident_id": incident_id}
