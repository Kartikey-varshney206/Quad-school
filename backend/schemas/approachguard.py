from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from backend.schemas.common import AnalysisStatus, Finding, SignalQuality
from backend.schemas.hookguard import HookRiskSummary, HookTextAnalysisResponse


class SMSAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=10000)
    sender_id: Optional[str] = Field(default=None, max_length=120)
    incident_id: Optional[str] = None


class WebsiteAnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=4, max_length=2048)
    claimed_brand: Optional[str] = Field(default=None, max_length=120)
    incident_id: Optional[str] = None


class WhatsAppTextAnalyzeRequest(BaseModel):
    text: Optional[str] = Field(default=None, max_length=15000)
    sender_label: Optional[str] = Field(default=None, max_length=120)
    incident_id: Optional[str] = None


class URLInspectionResult(BaseModel):
    url: str
    domain: str
    scheme: str
    is_shortener: bool = False
    has_ip_host: bool = False
    suspicious_tld: bool = False
    reputation_status: str = "unavailable"
    reputation_hits: List[str] = Field(default_factory=list)
    risk_indicators: List[str] = Field(default_factory=list)


class OCRResult(BaseModel):
    status: AnalysisStatus
    engine_used: str
    extracted_text: str = ""
    notes: str = ""


class QRDecodeResult(BaseModel):
    decoded: bool
    payloads: List[str] = Field(default_factory=list)
    payload_type: str = "unknown"  # url | upi | text | unknown
    upi_params: Dict[str, str] = Field(default_factory=dict)
    url_inspections: List[URLInspectionResult] = Field(default_factory=list)
    safety_notice: str = "QR payloads are decoded locally and NEVER opened or executed automatically."


class ApproachAnalysisResponse(BaseModel):
    analysis_id: Optional[str] = None
    channel: str
    status: AnalysisStatus
    persisted: bool = False
    approach_risk: Optional[int] = Field(default=None, ge=0, le=100)
    extracted_urls: List[URLInspectionResult] = Field(default_factory=list)
    ocr: Optional[OCRResult] = None
    qr: Optional[QRDecodeResult] = None
    impersonation_claims: List[str] = Field(default_factory=list)
    hook_analysis: Optional[HookTextAnalysisResponse] = None
    risk_summary: HookRiskSummary
    findings: List[Finding] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    explanation: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
