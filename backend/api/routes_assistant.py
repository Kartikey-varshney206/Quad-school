from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.core.rate_limit import limiter
from backend.core.security import AuthenticatedUser, get_current_user
from backend.schemas.assistant import (
    GuardianAnalyzeRequest,
    GuardianAnalyzeResponse,
    OutboundCallRequest,
    OutboundCallResponse,
)
from backend.services.elevenlabs.guardian import (
    get_elevenlabs_signed_session,
    run_guardian_assistant,
    trigger_guardian_outbound_call,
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


@router.post("/call", response_model=OutboundCallResponse)
@limiter.limit("5/minute")
async def guardian_outbound_call(
    request: Request,
    payload: OutboundCallRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> OutboundCallResponse:
    """Trigger an outbound Twilio call from FraudShield Guardian to the user's registered phone."""
    try:
        return await trigger_guardian_outbound_call(payload, user=user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
