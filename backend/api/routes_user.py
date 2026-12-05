from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from backend.core.security import AuthenticatedUser, get_current_user
from backend.database.repository import SupabaseRLSError, repo

router = APIRouter(prefix="/api/user", tags=["User & History"])


class TrustedContactCreate(BaseModel):
    contact_name: str = Field(..., min_length=2, max_length=120)
    verification_method: str = Field(..., min_length=2, max_length=200)
    consent_status: str = "pending"


@router.get("/history")
async def get_user_history(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Return the authenticated user's persisted analyses and incidents (RLS-scoped)."""
    try:
        analyses = await repo.list_analyses(user)
        incidents = await repo.list_incidents(user)
    except SupabaseRLSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
        "analyses": analyses,
        "incidents": incidents,
    }


@router.delete("/analyses/{analysis_id}")
async def delete_user_analysis(
    analysis_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Delete a specific analysis owned by the authenticated user."""
    try:
        deleted = await repo.delete_analysis(user, analysis_id)
    except SupabaseRLSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return {"deleted": deleted, "analysis_id": analysis_id}


@router.get("/trusted-contacts")
async def list_trusted_contacts(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return {"contacts": await repo.list_trusted_contacts(user)}


@router.post("/trusted-contacts")
async def add_trusted_contact(
    payload: TrustedContactCreate,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    try:
        contact = await repo.create_trusted_contact(
            user,
            contact_name=payload.contact_name,
            verification_method=payload.verification_method,
            consent_status=payload.consent_status,
        )
        return {"contact": contact}
    except SupabaseRLSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.delete("/trusted-contacts/{contact_id}")
async def remove_trusted_contact(
    contact_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    deleted = await repo.delete_trusted_contact(user, contact_id)
    return {"deleted": deleted, "contact_id": contact_id}
