from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from backend.core.rate_limit import limiter
from backend.core.security import AuthenticatedUser, get_current_user
from backend.schemas.hookguard import (
    FinancialIntentDetail,
    FinancialIntentRequest,
    HookTextAnalysisResponse,
    PressureAnalyzeRequest,
    PressureFindingDetail,
    TextAnalyzeRequest,
)
from backend.schemas.multimodal import (
    BioShieldRPPGAssessment,
    HookAudioAnalysisResponse,
    HookVideoAnalysisResponse,
)
from backend.services.hookguard.financial_intent.service import analyze_financial_intent
from backend.services.hookguard.orchestrator import (
    analyze_bioshield_live_chunk,
    analyze_hook_audio,
    analyze_hook_text,
    analyze_hook_video,
)
from backend.services.hookguard.pressure.service import analyze_pressure

router = APIRouter(prefix="/api/hook", tags=["HookGuard"])


@router.post("/analyze/text", response_model=HookTextAnalysisResponse)
@limiter.limit("30/minute")
async def hook_analyze_text(
    request: Request,
    payload: TextAnalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> HookTextAnalysisResponse:
    """Run full HookGuard contextual conversation, pressure, trust, and financial-intent analysis."""
    return await analyze_hook_text(payload, user=user)


@router.post("/analyze/pressure", response_model=dict)
@limiter.limit("30/minute")
async def hook_analyze_pressure(
    request: Request,
    payload: PressureAnalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Dedicated PressureGuard contextual psychological pressure analysis."""
    detail: PressureFindingDetail
    detail, mode = await analyze_pressure(payload.text, context_notes=payload.context_notes or "")
    return {
        "module_name": "pressure_guard",
        "analysis_mode": mode,
        "result": detail.model_dump(),
    }


@router.post("/analyze/financial-intent", response_model=dict)
@limiter.limit("30/minute")
async def hook_analyze_financial_intent(
    request: Request,
    payload: FinancialIntentRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Dedicated Financial Intent & credential-request analysis."""
    detail: FinancialIntentDetail
    detail, mode = await analyze_financial_intent(payload.text, context_notes=payload.context_notes or "")
    return {
        "module_name": "financial_intent",
        "analysis_mode": mode,
        "result": detail.model_dump(),
    }


@router.post("/analyze/audio", response_model=HookAudioAnalysisResponse)
@limiter.limit("20/minute")
async def hook_analyze_audio(
    request: Request,
    file: UploadFile = File(...),
    relationship_claimed: Optional[str] = Form(default=None),
    incident_id: Optional[str] = Form(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> HookAudioAnalysisResponse:
    """Analyze uploaded audio with AASIST deepfake detection + STT + HookGuard text pipeline."""
    raw_bytes = await file.read()
    try:
        return await analyze_hook_audio(
            raw_bytes,
            file.filename or "upload.wav",
            relationship_claimed=relationship_claimed,
            incident_id=incident_id,
            user=user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/analyze/bioshield-live", response_model=BioShieldRPPGAssessment)
@limiter.limit("30/minute")
async def hook_analyze_bioshield_live(
    request: Request,
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(get_current_user),
) -> BioShieldRPPGAssessment:
    """Real-time BioShield rPPG analysis for live webcam/phone-camera video chunks."""
    raw_bytes = await file.read()
    try:
        return analyze_bioshield_live_chunk(raw_bytes, file.filename or "live_chunk.webm")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/analyze/video", response_model=HookVideoAnalysisResponse)
@limiter.limit("12/minute")
async def hook_analyze_video(
    request: Request,
    file: UploadFile = File(...),
    incident_id: Optional[str] = Form(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> HookVideoAnalysisResponse:
    """Analyze uploaded video with OpenCV/MediaPipe, Video Deepfake Classifier, and BioShield rPPG."""
    raw_bytes = await file.read()
    try:
        return await analyze_hook_video(
            raw_bytes,
            file.filename or "upload.mp4",
            incident_id=incident_id,
            user=user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/analyze/bioshield-live", response_model=BioShieldRPPGAssessment)
@limiter.limit("30/minute")
async def hook_analyze_bioshield_live(
    request: Request,
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(get_current_user),
) -> BioShieldRPPGAssessment:
    """Real-time BioShield rPPG analysis for live webcam/phone-camera video chunks."""
    raw_bytes = await file.read()
    try:
        return analyze_bioshield_live_chunk(raw_bytes, file.filename or "live_chunk.webm")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
