from datetime import datetime, timezone
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from backend.schemas.common import AnalysisStatus, Finding, SignalQuality
from backend.schemas.hookguard import HookRiskSummary, HookTextAnalysisResponse


class AudioQualityMetrics(BaseModel):
    duration_seconds: float = 0.0
    sample_rate_hz: int = 16000
    rms_level: float = 0.0
    clipping_ratio: float = 0.0
    signal_quality: SignalQuality = SignalQuality.SUFFICIENT
    quality_notes: List[str] = Field(default_factory=list)


class AASISTAssessment(BaseModel):
    status: AnalysisStatus
    model_name: str = "AASIST (clovaai/aasist)"
    windows_evaluated: int = 0
    raw_spoof_logit: Optional[float] = None
    raw_bonafide_logit: Optional[float] = None
    uncalibrated_spoof_score: Optional[float] = Field(
        default=None,
        description="Uncalibrated softmax spoof score (0-1); not a calibrated fraud probability.",
    )
    assessment: str
    calibration_warning: str = (
        "AASIST scores are uncalibrated anti-spoofing outputs trained on ASVspoof2019 LA. "
        "Noise, telephone compression, codecs, accents, or unseen synthesis systems can affect scores."
    )


class TranscriptionResult(BaseModel):
    status: AnalysisStatus
    provider: str = "elevenlabs_scribe"
    transcript: Optional[str] = None
    language: Optional[str] = None
    notes: str = ""


class HookAudioAnalysisResponse(BaseModel):
    analysis_id: Optional[str] = None
    status: AnalysisStatus
    persisted: bool = False
    audio_quality: AudioQualityMetrics
    voice_deepfake: AASISTAssessment
    transcription: TranscriptionResult
    transcript_hook_analysis: Optional[HookTextAnalysisResponse] = None
    risk_summary: HookRiskSummary
    findings: List[Finding] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    explanation: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class FrameDeepfakeScore(BaseModel):
    frame_index: int
    timestamp_sec: float
    uncalibrated_fake_score: float


class VideoDeepfakeAssessment(BaseModel):
    status: AnalysisStatus
    model_name: str
    frames_evaluated: int = 0
    faces_detected_ratio: float = 0.0
    mean_fake_score: Optional[float] = None
    max_fake_score: Optional[float] = None
    frame_scores: List[FrameDeepfakeScore] = Field(default_factory=list)
    assessment: str
    uncertainty_note: str = (
        "Frame-level classifier scores are uncalibrated indicators and depend on resolution, "
        "compression, lighting, and face angle."
    )


class RPPGMethodResult(BaseModel):
    method: str  # "POS" or "CHROM"
    estimated_bpm: Optional[float] = None
    spectral_snr_db: Optional[float] = None
    peak_power_ratio: Optional[float] = None


class BioShieldRPPGAssessment(BaseModel):
    status: AnalysisStatus
    signal_quality: SignalQuality
    fps: float = 0.0
    duration_seconds: float = 0.0
    tracked_frames: int = 0
    rois_extracted: List[str] = Field(default_factory=list)
    pos_result: Optional[RPPGMethodResult] = None
    chrom_result: Optional[RPPGMethodResult] = None
    roi_bpm_estimates: Dict[str, Optional[float]] = Field(default_factory=dict)
    quality_reasons: List[str] = Field(default_factory=list)
    assessment: str
    limitations_notice: str = (
        "BioShield rPPG is supporting physiological signal evidence only. It is NOT proof of identity, "
        "and missing or weak pulse signals do NOT prove a video is fake—poor lighting, motion, "
        "compression, or low FPS frequently degrade rPPG."
    )


class HookVideoAnalysisResponse(BaseModel):
    analysis_id: Optional[str] = None
    status: AnalysisStatus
    persisted: bool = False
    video_deepfake: VideoDeepfakeAssessment
    bioshield_rppg: BioShieldRPPGAssessment
    risk_summary: HookRiskSummary
    findings: List[Finding] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    explanation: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
