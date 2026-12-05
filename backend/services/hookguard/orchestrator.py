import shutil
from pathlib import Path
from typing import List, Optional

from backend.core.logging import logger
from backend.core.security import AuthenticatedUser
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.common import AnalysisStatus, Finding, FindingCategory, SignalQuality
from backend.schemas.hookguard import (
    HookTextAnalysisResponse,
    TextAnalyzeRequest,
)
from backend.schemas.multimodal import (
    BioShieldRPPGAssessment,
    HookAudioAnalysisResponse,
    HookVideoAnalysisResponse,
)
from backend.services.hookguard.bioshield.rppg import analyze_bioshield_rppg
from backend.services.hookguard.context_adapter import (
    build_approach_finding,
    format_approach_context_note,
)
from backend.services.hookguard.conversation import run_conversation_pipeline
from backend.services.hookguard.video.deepfake_detector import video_deepfake_detector
from backend.services.hookguard.video.preprocess import extract_video_features
from backend.services.hookguard.voice.aasist_detector import aasist_detector
from backend.services.hookguard.voice.preprocess import preprocess_audio_bytes
from backend.services.hookguard.voice.stt import transcribe_audio_file
from backend.services.risk_engine.engine import (
    compute_hook_risk_summary,
    generate_recommendations,
)


async def analyze_hook_text(
    req: TextAnalyzeRequest,
    user: Optional[AuthenticatedUser] = None,
) -> HookTextAnalysisResponse:
    """Primary HookGuard text orchestration pipeline (works independently of ApproachGuard)."""
    extra_parts = []
    if req.relationship_claimed:
        extra_parts.append(f"Claimed relationship/role: {req.relationship_claimed}")
    approach_note = format_approach_context_note(req.approach_context)
    if approach_note:
        extra_parts.append(approach_note)
    context_notes = "\n".join(extra_parts)

    conversation, pressure, trust, financial, explanation, mode = await run_conversation_pipeline(
        req.text,
        context_notes=context_notes,
    )

    findings: List[Finding] = [
        Finding(
            module_name="pressure_guard",
            category=FindingCategory.SCAM_INTENT,
            description=pressure.explanation,
            evidence=pressure.evidence_quotes or pressure.triggered_dimensions,
            model_output={
                "severity_score": pressure.severity_score,
                "triggered_dimensions": pressure.triggered_dimensions,
                "analysis_mode": mode,
            },
            confidence="contextual" if mode == "llm_contextual" else "low_fallback",
            uncertainty="Prototype contextual indicator; not a calibrated fraud probability.",
            signal_quality=SignalQuality.SUFFICIENT if mode == "llm_contextual" else SignalQuality.DEGRADED,
            recommended_action="Pause and verify with a trusted contact before responding to urgent demands.",
        ),
        Finding(
            module_name="trust_manipulation",
            category=FindingCategory.SCAM_INTENT,
            description=f"{trust.explanation} ({trust.identity_verification_note})",
            evidence=trust.evidence_quotes or trust.impersonated_roles,
            model_output={
                "severity_score": trust.severity_score,
                "impersonated_roles": trust.impersonated_roles,
                "analysis_mode": mode,
            },
            confidence="contextual" if mode == "llm_contextual" else "low_fallback",
            uncertainty="Claimed identity cannot be verified from message content alone.",
            signal_quality=SignalQuality.SUFFICIENT if mode == "llm_contextual" else SignalQuality.DEGRADED,
            recommended_action="Verify identity using an independently known phone number or official channel.",
        ),
        Finding(
            module_name="financial_intent",
            category=FindingCategory.SCAM_INTENT,
            description=financial.explanation,
            evidence=financial.evidence_quotes or financial.detected_intents,
            model_output={
                "severity_score": financial.severity_score,
                "detected_intents": financial.detected_intents,
                "analysis_mode": mode,
            },
            confidence="contextual" if mode == "llm_contextual" else "low_fallback",
            uncertainty="Prototype intent indicator; never share credentials or execute unverified payments.",
            signal_quality=SignalQuality.SUFFICIENT if mode == "llm_contextual" else SignalQuality.DEGRADED,
            recommended_action="Never share OTPs, PINs, CVVs, passwords, or remote access.",
        ),
    ]

    approach_finding = build_approach_finding(req.approach_context)
    if approach_finding is not None:
        findings.append(approach_finding)

    approach_risk = req.approach_context.approach_risk_score if req.approach_context else None
    risk_summary = compute_hook_risk_summary(
        pressure=pressure,
        trust=trust,
        financial=financial,
        synthetic_media_risk=None,
        approach_risk=approach_risk,
    )
    recommended_actions = generate_recommendations(pressure, trust, financial)

    analysis_id: Optional[str] = None
    persisted = False
    if user is not None:
        try:
            signal_rows = [
                {
                    "signal_name": f.module_name,
                    "evidence": "; ".join(f.evidence[:5]),
                    "score": (f.model_output or {}).get("severity_score"),
                    "confidence": f.confidence,
                    "quality_status": f.signal_quality.value,
                }
                for f in findings
            ]
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="hook",
                module_name="hookguard_text",
                input_type="text",
                analysis_status=AnalysisStatus.COMPLETED.value,
                risk_score=risk_summary.hook_risk,
                explanation=explanation,
                raw_metadata={
                    "analysis_mode": mode,
                    "risk_summary": risk_summary.model_dump(),
                    "conversation": conversation.model_dump(),
                },
                signals=signal_rows,
                incident_id=req.incident_id,
            )
            persisted = analysis_id is not None
        except SupabaseRLSError as exc:
            logger.warning("Could not persist HookGuard text analysis to Supabase: %s", exc)

    return HookTextAnalysisResponse(
        analysis_id=analysis_id,
        status=AnalysisStatus.COMPLETED,
        persisted=persisted,
        conversation=conversation,
        pressure=pressure,
        trust_manipulation=trust,
        financial_intent=financial,
        risk_summary=risk_summary,
        findings=findings,
        recommended_actions=recommended_actions,
        explanation=explanation,
        analysis_mode=mode,
    )


async def analyze_hook_audio(
    raw_bytes: bytes,
    filename: str,
    *,
    relationship_claimed: Optional[str] = None,
    incident_id: Optional[str] = None,
    user: Optional[AuthenticatedUser] = None,
) -> HookAudioAnalysisResponse:
    """HookGuard audio pipeline: validate -> preprocess -> AASIST -> STT -> text pipeline."""
    wav_path = ""
    try:
        waveform, audio_quality, wav_path = preprocess_audio_bytes(raw_bytes, filename)
        aasist_res = aasist_detector.infer(waveform)
        stt_res = await transcribe_audio_file(wav_path)
    finally:
        if wav_path:
            shutil.rmtree(Path(wav_path).parent, ignore_errors=True)

    transcript_analysis: Optional[HookTextAnalysisResponse] = None
    if stt_res.transcript:
        transcript_analysis = await analyze_hook_text(
            TextAnalyzeRequest(
                text=stt_res.transcript,
                relationship_claimed=relationship_claimed,
                incident_id=None,
            ),
            user=None,
        )

    synthetic_media_risk: Optional[int] = None
    if aasist_res.uncalibrated_spoof_score is not None and aasist_res.status != AnalysisStatus.UNAVAILABLE:
        synthetic_media_risk = round(aasist_res.uncalibrated_spoof_score * 100)

    risk_summary = compute_hook_risk_summary(
        pressure=transcript_analysis.pressure if transcript_analysis else None,
        trust=transcript_analysis.trust_manipulation if transcript_analysis else None,
        financial=transcript_analysis.financial_intent if transcript_analysis else None,
        synthetic_media_risk=synthetic_media_risk,
        approach_risk=None,
    )

    findings: List[Finding] = [
        Finding(
            module_name="aasist_voice_deepfake",
            category=FindingCategory.SYNTHETIC_MEDIA,
            description=aasist_res.assessment,
            evidence=[
                f"duration={audio_quality.duration_seconds}s",
                f"windows={aasist_res.windows_evaluated}",
                *(audio_quality.quality_notes[:3]),
            ],
            model_output={
                "uncalibrated_spoof_score": aasist_res.uncalibrated_spoof_score,
                "raw_spoof_logit": aasist_res.raw_spoof_logit,
                "raw_bonafide_logit": aasist_res.raw_bonafide_logit,
            },
            confidence="uncalibrated_model" if aasist_res.status == AnalysisStatus.COMPLETED else "low",
            uncertainty=aasist_res.calibration_warning,
            signal_quality=audio_quality.signal_quality,
            recommended_action="Never verify a caller's identity by voice alone; call back on a trusted saved number.",
        )
    ]
    if transcript_analysis:
        findings.extend(transcript_analysis.findings)

    recommended_actions = generate_recommendations(
        transcript_analysis.pressure if transcript_analysis else None,
        transcript_analysis.trust_manipulation if transcript_analysis else None,
        transcript_analysis.financial_intent if transcript_analysis else None,
        synthetic_media_risk=synthetic_media_risk,
    )

    overall_status = (
        AnalysisStatus.COMPLETED
        if aasist_res.status == AnalysisStatus.COMPLETED or transcript_analysis is not None
        else aasist_res.status
    )

    explanation_parts = [aasist_res.assessment]
    if transcript_analysis:
        explanation_parts.append(f"Transcript analysis: {transcript_analysis.explanation}")
    else:
        explanation_parts.append(f"Transcription status: {stt_res.notes}")
    explanation = " ".join(explanation_parts)

    analysis_id: Optional[str] = None
    persisted = False
    if user is not None:
        try:
            signal_rows = [
                {
                    "signal_name": f.module_name,
                    "evidence": "; ".join(f.evidence[:5]),
                    "score": synthetic_media_risk if f.category == FindingCategory.SYNTHETIC_MEDIA else (f.model_output or {}).get("severity_score"),
                    "confidence": f.confidence,
                    "quality_status": f.signal_quality.value,
                }
                for f in findings
            ]
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="hook",
                module_name="hookguard_audio",
                input_type="audio",
                analysis_status=overall_status.value,
                risk_score=risk_summary.hook_risk,
                explanation=explanation,
                raw_metadata={
                    "audio_quality": audio_quality.model_dump(),
                    "aasist": aasist_res.model_dump(),
                    "transcription_status": stt_res.status.value,
                    "risk_summary": risk_summary.model_dump(),
                },
                signals=signal_rows,
                incident_id=incident_id,
            )
            persisted = analysis_id is not None
        except SupabaseRLSError as exc:
            logger.warning("Could not persist HookGuard audio analysis: %s", exc)

    return HookAudioAnalysisResponse(
        analysis_id=analysis_id,
        status=overall_status,
        persisted=persisted,
        audio_quality=audio_quality,
        voice_deepfake=aasist_res,
        transcription=stt_res,
        transcript_hook_analysis=transcript_analysis,
        risk_summary=risk_summary,
        findings=findings,
        recommended_actions=recommended_actions,
        explanation=explanation,
    )


async def analyze_hook_video(
    raw_bytes: bytes,
    filename: str,
    *,
    incident_id: Optional[str] = None,
    user: Optional[AuthenticatedUser] = None,
) -> HookVideoAnalysisResponse:
    """HookGuard video pipeline: frame/landmark extraction -> deepfake classifier -> BioShield rPPG."""
    video_data = extract_video_features(raw_bytes, filename)
    video_res = video_deepfake_detector.infer(video_data)
    rppg_res = analyze_bioshield_rppg(video_data)

    synthetic_media_risk: Optional[int] = None
    if video_res.mean_fake_score is not None and video_res.status != AnalysisStatus.UNAVAILABLE:
        synthetic_media_risk = round(video_res.mean_fake_score * 100)

    risk_summary = compute_hook_risk_summary(
        synthetic_media_risk=synthetic_media_risk,
        approach_risk=None,
    )

    findings: List[Finding] = [
        Finding(
            module_name="video_deepfake_classifier",
            category=FindingCategory.SYNTHETIC_MEDIA,
            description=video_res.assessment,
            evidence=[
                f"frames_evaluated={video_res.frames_evaluated}",
                f"faces_detected_ratio={video_res.faces_detected_ratio}",
                f"landmarks={video_data.landmark_method}",
            ],
            model_output={
                "mean_fake_score": video_res.mean_fake_score,
                "max_fake_score": video_res.max_fake_score,
            },
            confidence="uncalibrated_model" if video_res.status == AnalysisStatus.COMPLETED else "low",
            uncertainty=video_res.uncertainty_note,
            signal_quality=(
                SignalQuality.SUFFICIENT if video_res.faces_detected_ratio >= 0.7 else SignalQuality.DEGRADED
            ),
            recommended_action="Do not rely on video appearance alone to confirm identity.",
        ),
        Finding(
            module_name="bioshield_rppg",
            category=FindingCategory.SYNTHETIC_MEDIA,
            description=rppg_res.assessment,
            evidence=[
                f"fps={rppg_res.fps}",
                f"tracked_frames={rppg_res.tracked_frames}",
                f"rois={','.join(rppg_res.rois_extracted)}",
                *(rppg_res.quality_reasons[:3]),
            ],
            model_output={
                "pos": rppg_res.pos_result.model_dump() if rppg_res.pos_result else None,
                "chrom": rppg_res.chrom_result.model_dump() if rppg_res.chrom_result else None,
            },
            confidence="supporting_physiological" if rppg_res.signal_quality == SignalQuality.SUFFICIENT else "low",
            uncertainty=rppg_res.limitations_notice,
            signal_quality=rppg_res.signal_quality,
            recommended_action="Treat rPPG strictly as supporting evidence; verify identity independently.",
        ),
    ]

    recommended_actions = generate_recommendations(
        None,
        None,
        None,
        synthetic_media_risk=synthetic_media_risk,
    )

    overall_status = (
        AnalysisStatus.COMPLETED
        if video_res.status == AnalysisStatus.COMPLETED
        else (AnalysisStatus.INCONCLUSIVE if rppg_res.status != AnalysisStatus.UNAVAILABLE else video_res.status)
    )
    explanation = f"{video_res.assessment} BioShield rPPG: {rppg_res.assessment}"

    analysis_id: Optional[str] = None
    persisted = False
    if user is not None:
        try:
            signal_rows = [
                {
                    "signal_name": f.module_name,
                    "evidence": "; ".join(f.evidence[:5]),
                    "score": synthetic_media_risk if f.module_name == "video_deepfake_classifier" else None,
                    "confidence": f.confidence,
                    "quality_status": f.signal_quality.value,
                }
                for f in findings
            ]
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="hook",
                module_name="hookguard_video_bioshield",
                input_type="video",
                analysis_status=overall_status.value,
                risk_score=risk_summary.hook_risk,
                explanation=explanation,
                raw_metadata={
                    "video_deepfake": video_res.model_dump(),
                    "bioshield_rppg": rppg_res.model_dump(),
                    "risk_summary": risk_summary.model_dump(),
                },
                signals=signal_rows,
                incident_id=incident_id,
            )
            persisted = analysis_id is not None
        except SupabaseRLSError as exc:
            logger.warning("Could not persist HookGuard video analysis: %s", exc)

    return HookVideoAnalysisResponse(
        analysis_id=analysis_id,
        status=overall_status,
        persisted=persisted,
        video_deepfake=video_res,
        bioshield_rppg=rppg_res,
        risk_summary=risk_summary,
        findings=findings,
        recommended_actions=recommended_actions,
        explanation=explanation,
    )


def analyze_bioshield_live_chunk(raw_bytes: bytes, filename: str = "live_chunk.webm") -> BioShieldRPPGAssessment:
    """Fast real-time BioShield rPPG pipeline for live camera chunks (skips heavy ViT classifier)."""
    video_data = extract_video_features(
        raw_bytes,
        filename,
        max_classifier_frames=1,
        max_rppg_seconds=6.0,
        landmark_stride=6,
    )
    return analyze_bioshield_rppg(video_data)
