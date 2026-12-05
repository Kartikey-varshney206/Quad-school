from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status

from backend.core.rate_limit import limiter
from backend.core.security import AuthenticatedUser, get_current_user
from backend.schemas.approachguard import (
    ApproachAnalysisResponse,
    SMSAnalyzeRequest,
    WebsiteAnalyzeRequest,
)
from backend.services.approachguard.ad_service import analyze_advertisement
from backend.services.approachguard.call_service import analyze_call_recording
from backend.services.approachguard.qr.service import analyze_qr_image
from backend.services.approachguard.sms_service import analyze_sms
from backend.services.approachguard.websites.service import analyze_website
from backend.services.approachguard.whatsapp_service import analyze_whatsapp

router = APIRouter(prefix="/api/approach", tags=["ApproachGuard (Supporting)"])


@router.post("/analyze/call", response_model=ApproachAnalysisResponse)
@limiter.limit("20/minute")
async def approach_analyze_call(
    request: Request,
    file: UploadFile = File(...),
    claimed_caller: Optional[str] = Form(default=None),
    incident_id: Optional[str] = Form(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ApproachAnalysisResponse:
    raw_bytes = await file.read()
    try:
        return await analyze_call_recording(
            raw_bytes,
            file.filename or "call.wav",
            claimed_caller=claimed_caller,
            incident_id=incident_id,
            user=user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post("/analyze/sms", response_model=ApproachAnalysisResponse)
@limiter.limit("30/minute")
async def approach_analyze_sms(
    request: Request,
    payload: SMSAnalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ApproachAnalysisResponse:
    return await analyze_sms(payload, user=user)


@router.post("/analyze/whatsapp", response_model=ApproachAnalysisResponse)
@limiter.limit("25/minute")
async def approach_analyze_whatsapp(
    request: Request,
    text: Optional[str] = Form(default=None),
    sender_label: Optional[str] = Form(default=None),
    incident_id: Optional[str] = Form(default=None),
    screenshot: Optional[UploadFile] = File(default=None),
    voice_note: Optional[UploadFile] = File(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ApproachAnalysisResponse:
    screenshot_bytes = await screenshot.read() if screenshot else None
    voice_bytes = await voice_note.read() if voice_note else None
    try:
        return await analyze_whatsapp(
            text=text,
            screenshot_bytes=screenshot_bytes,
            voice_bytes=voice_bytes,
            voice_filename=voice_note.filename or "voice.ogg" if voice_note else "voice.ogg",
            sender_label=sender_label,
            incident_id=incident_id,
            user=user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/analyze/website", response_model=ApproachAnalysisResponse)
@limiter.limit("25/minute")
async def approach_analyze_website(
    request: Request,
    payload: WebsiteAnalyzeRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> ApproachAnalysisResponse:
    try:
        return await analyze_website(payload, user=user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/analyze/advertisement", response_model=ApproachAnalysisResponse)
@limiter.limit("20/minute")
async def approach_analyze_advertisement(
    request: Request,
    screenshot: UploadFile = File(...),
    caption_text: Optional[str] = Form(default=None),
    incident_id: Optional[str] = Form(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ApproachAnalysisResponse:
    raw_bytes = await screenshot.read()
    try:
        return await analyze_advertisement(
            raw_bytes,
            caption_text=caption_text,
            incident_id=incident_id,
            user=user,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/analyze/qr", response_model=ApproachAnalysisResponse)
@limiter.limit("30/minute")
async def approach_analyze_qr(
    request: Request,
    image: UploadFile = File(...),
    incident_id: Optional[str] = Form(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> ApproachAnalysisResponse:
    raw_bytes = await image.read()
    try:
        return await analyze_qr_image(raw_bytes, incident_id=incident_id, user=user)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
