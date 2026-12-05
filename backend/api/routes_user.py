from fastapi import APIRouter, Depends, HTTPException, status

from backend.core.security import AuthenticatedUser, get_current_user
from backend.database.repository import SupabaseRLSError, repo

router = APIRouter(prefix="/api/user", tags=["User & History"])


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
