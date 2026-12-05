from typing import Optional

from backend.core.security import AuthenticatedUser
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.approachguard import ApproachAnalysisResponse, OCRResult
from backend.schemas.common import AnalysisStatus, Finding, FindingCategory, SignalQuality
from backend.schemas.hookguard import ApproachContextInput, TextAnalyzeRequest
from backend.services.approachguard.identity.service import detect_initial_impersonation
from backend.services.approachguard.ocr import extract_text_from_image_bytes
from backend.services.approachguard.websites.reputation import extract_urls_from_text, inspect_url
from backend.services.hookguard.orchestrator import analyze_hook_audio, analyze_hook_text
from backend.services.risk_engine.engine import compute_hook_risk_summary


async def analyze_whatsapp(
    *,
    text: Optional[str] = None,
    screenshot_bytes: Optional[bytes] = None,
    voice_bytes: Optional[bytes] = None,
    voice_filename: str = "voice_note.ogg",
    sender_label: Optional[str] = None,
    incident_id: Optional[str] = None,
    user: Optional[AuthenticatedUser] = None,
) -> ApproachAnalysisResponse:
    """Analyze user-supplied WhatsApp text, screenshot (OCR), or voice note safely."""
    ocr_res: Optional[OCRResult] = None
    combined_parts = []
    if text and text.strip():
        combined_parts.append(text.strip())

    if screenshot_bytes:
        ocr_res = await extract_text_from_image_bytes(screenshot_bytes)
        if ocr_res.extracted_text:
            combined_parts.append(ocr_res.extracted_text)

    audio_res = None
    if voice_bytes:
        audio_res = await analyze_hook_audio(
            voice_bytes,
            voice_filename,
            relationship_claimed=sender_label,
            incident_id=None,
            user=None,
        )
        if audio_res.transcription.transcript:
            combined_parts.append(audio_res.transcription.transcript)

    combined_text = "\n\n".join(combined_parts).strip()
    if not combined_text and audio_res is None:
        return ApproachAnalysisResponse(
            channel="whatsapp",
            status=AnalysisStatus.INCONCLUSIVE,
            ocr=ocr_res,
            risk_summary=compute_hook_risk_summary(approach_risk=None),
            recommended_actions=["Provide WhatsApp message text, a readable screenshot, or a voice note."],
            explanation="No text or voice content could be extracted from the WhatsApp submission.",
        )

    urls = extract_urls_from_text(combined_text)
    url_results = [await inspect_url(u) for u in urls]
    claims = detect_initial_impersonation(combined_text)

    approach_score = min(
        100,
        15 * sum(len(u.risk_indicators) for u in url_results)
        + 25 * sum(len(u.reputation_hits) for u in url_results)
        + 15 * len(claims)
        + (10 if urls else 0),
    )

    hook_res = None
    if combined_text:
        hook_res = await analyze_hook_text(
            TextAnalyzeRequest(
                text=combined_text,
                relationship_claimed=sender_label,
                approach_context=ApproachContextInput(
                    channel="whatsapp",
                    sender_claim=sender_label,
                    urls=urls,
                    summary=f"WhatsApp input ({len(urls)} URL(s), {len(claims)} impersonation claim(s))",
                    approach_risk_score=approach_score,
                ),
            ),
            user=None,
        )

    risk_summary = (
        hook_res.risk_summary
        if hook_res
        else (audio_res.risk_summary if audio_res else compute_hook_risk_summary(approach_risk=approach_score))
    )

    findings = [
        Finding(
            module_name="approach_whatsapp",
            category=FindingCategory.APPROACH_VECTOR,
            description=f"WhatsApp inspection ({len(urls)} URL(s), OCR={ocr_res.engine_used if ocr_res else 'none'}).",
            evidence=[*urls, *claims] or [combined_text[:160]],
            model_output={"approach_risk": approach_score},
            confidence="contextual",
            uncertainty="User-supplied WhatsApp content only; no unauthorized private message access.",
            signal_quality=SignalQuality.SUFFICIENT,
            recommended_action="Do not click prize/fee links or send money to unverified WhatsApp contacts.",
        )
    ]
    if hook_res:
        findings.extend(hook_res.findings)
    if audio_res:
        findings.extend(audio_res.findings)

    explanation = (
        hook_res.explanation
        if hook_res
        else (audio_res.explanation if audio_res else "WhatsApp context evaluated.")
    )

    analysis_id = None
    persisted = False
    if user is not None:
        try:
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="approach",
                module_name="approach_whatsapp",
                input_type="whatsapp",
                analysis_status=AnalysisStatus.COMPLETED.value,
                risk_score=risk_summary.overall_risk,
                explanation=explanation,
                raw_metadata={"urls": [u.model_dump() for u in url_results], "ocr": ocr_res.model_dump() if ocr_res else None},
                signals=[
                    {
                        "signal_name": f.module_name,
                        "evidence": "; ".join(f.evidence[:5]),
                        "score": approach_score if f.module_name == "approach_whatsapp" else None,
                        "confidence": f.confidence,
                        "quality_status": f.signal_quality.value,
                    }
                    for f in findings
                ],
                incident_id=incident_id,
            )
            persisted = analysis_id is not None
        except SupabaseRLSError:
            pass

    return ApproachAnalysisResponse(
        analysis_id=analysis_id,
        channel="whatsapp",
        status=AnalysisStatus.COMPLETED,
        persisted=persisted,
        approach_risk=approach_score,
        extracted_urls=url_results,
        ocr=ocr_res,
        impersonation_claims=claims,
        hook_analysis=hook_res,
        risk_summary=risk_summary,
        findings=findings,
        recommended_actions=(
            hook_res.recommended_actions
            if hook_res
            else (audio_res.recommended_actions if audio_res else ["Verify independently before acting."])
        ),
        explanation=explanation,
        metadata={"voice_deepfake": audio_res.voice_deepfake.model_dump() if audio_res else None},
    )
