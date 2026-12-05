from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.core.rate_limit import limiter
from backend.core.security import AuthenticatedUser, get_current_user
from backend.schemas.assistant import GuardianAnalyzeRequest, GuardianAnalyzeResponse
from backend.services.elevenlabs.guardian import (
    get_elevenlabs_signed_session,
    run_guardian_assistant,
)

router = APIRouter(prefix="/api/assistant", tags=["FraudShield Guardian (ElevenLabs)"])


@router.post("/analyze", response_model=GuardianAnalyzeResponse)
@limiter.limit("25/minute")
async def guardian_analyze(
    request: Request,
    payload: GuardianAnalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> GuardianAnalyzeResponse:
    """Backend tool endpoint used by FraudShield Guardian to run and explain real backend checks."""
    try:
        return await run_guardian_assistant(payload, user=user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/session")
async def guardian_session(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Return a short-lived ElevenLabs Agent signed URL without exposing API keys."""
    return await get_elevenlabs_signed_session()
