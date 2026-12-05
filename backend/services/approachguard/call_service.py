from typing import Optional

from backend.core.security import AuthenticatedUser
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.approachguard import ApproachAnalysisResponse
from backend.schemas.common import AnalysisStatus, Finding, FindingCategory, SignalQuality
from backend.services.approachguard.identity.service import detect_initial_impersonation
from backend.services.hookguard.orchestrator import analyze_hook_audio


async def analyze_call_recording(
    raw_bytes: bytes,
    filename: str,
    *,
    claimed_caller: Optional[str] = None,
    incident_id: Optional[str] = None,
    user: Optional[AuthenticatedUser] = None,
) -> ApproachAnalysisResponse:
    """Analyze user-uploaded call recording: transcribe, detect impersonation, and forward to HookGuard."""
    audio_res = await analyze_hook_audio(
        raw_bytes,
        filename,
        relationship_claimed=claimed_caller,
        incident_id=None,
        user=None,
    )

    transcript = audio_res.transcription.transcript or ""
    claims = detect_initial_impersonation(transcript) if transcript else []
    if claimed_caller:
        claims.append(f"user_reported_claim: '{claimed_caller}'")

    approach_score = min(100, 20 * len(claims) + (20 if audio_res.voice_deepfake.uncalibrated_spoof_score and audio_res.voice_deepfake.uncalibrated_spoof_score >= 0.7 else 0))

    findings = [
        Finding(
            module_name="approach_call",
            category=FindingCategory.APPROACH_VECTOR,
            description="Analyzed user-uploaded call recording and forwarded transcript/media signals to HookGuard.",
            evidence=claims or [f"audio_duration={audio_res.audio_quality.duration_seconds}s"],
            model_output={"approach_risk": approach_score, "stt_status": audio_res.transcription.status.value},
            confidence="contextual",
            uncertainty="Caller ID and voice alone never prove identity.",
            signal_quality=audio_res.audio_quality.signal_quality,
            recommended_action="Hang up and dial the organization's official published number independently.",
        ),
        *audio_res.findings,
    ]

    analysis_id = None
    persisted = False
    if user is not None:
        try:
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="approach",
                module_name="approach_call",
                input_type="audio",
                analysis_status=audio_res.status.value,
                risk_score=audio_res.risk_summary.overall_risk,
                explanation=audio_res.explanation,
                raw_metadata={"claims": claims, "aasist": audio_res.voice_deepfake.model_dump()},
                signals=[
                    {
                        "signal_name": f.module_name,
                        "evidence": "; ".join(f.evidence[:5]),
                        "score": approach_score if f.module_name == "approach_call" else None,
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
        channel="call",
        status=audio_res.status,
        persisted=persisted,
        approach_risk=approach_score,
        impersonation_claims=claims,
        hook_analysis=audio_res.transcript_hook_analysis,
        risk_summary=audio_res.risk_summary,
        findings=findings,
        recommended_actions=audio_res.recommended_actions,
        explanation=audio_res.explanation,
        metadata={
            "voice_deepfake": audio_res.voice_deepfake.model_dump(),
            "transcription": audio_res.transcription.model_dump(),
        },
    )
