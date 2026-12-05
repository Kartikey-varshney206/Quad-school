from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, Field

from backend.schemas.common import AnalysisStatus, Finding, RiskBand


class ApproachContextInput(BaseModel):
    """Optional supporting context passed from ApproachGuard into HookGuard."""

    channel: Optional[str] = Field(default=None, max_length=64)
    sender_claim: Optional[str] = Field(default=None, max_length=256)
    urls: List[str] = Field(default_factory=list, max_length=20)
    summary: Optional[str] = Field(default=None, max_length=2000)
    approach_risk_score: Optional[int] = Field(default=None, ge=0, le=100)


class TextAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=20000)
    relationship_claimed: Optional[str] = Field(default=None, max_length=120)
    incident_id: Optional[str] = None
    approach_context: Optional[ApproachContextInput] = None


class PressureAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=20000)
    context_notes: Optional[str] = Field(default=None, max_length=2000)


class FinancialIntentRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=20000)
    context_notes: Optional[str] = Field(default=None, max_length=2000)


class ConversationExtraction(BaseModel):
    people_mentioned: List[str] = Field(default_factory=list)
    organizations_mentioned: List[str] = Field(default_factory=list)
    important_claims: List[str] = Field(default_factory=list)
    requests_and_instructions: List[str] = Field(default_factory=list)


class PressureFindingDetail(BaseModel):
    triggered_dimensions: List[str] = Field(default_factory=list)
    evidence_quotes: List[str] = Field(default_factory=list)
    severity_score: int = Field(default=0, ge=0, le=100)
    explanation: str


class TrustManipulationDetail(BaseModel):
    impersonated_roles: List[str] = Field(default_factory=list)
    trust_tactics: List[str] = Field(default_factory=list)
    evidence_quotes: List[str] = Field(default_factory=list)
    identity_verification_note: str = (
        "Voice, appearance, or claimed identity in a message never proves a person's real identity."
    )
    severity_score: int = Field(default=0, ge=0, le=100)
    explanation: str


class FinancialIntentDetail(BaseModel):
    detected_intents: List[str] = Field(default_factory=list)
    evidence_quotes: List[str] = Field(default_factory=list)
    severity_score: int = Field(default=0, ge=0, le=100)
    explanation: str


class HookRiskSummary(BaseModel):
    hook_risk: Optional[int] = Field(default=None, ge=0, le=100)
    approach_risk: Optional[int] = Field(default=None, ge=0, le=100)
    overall_risk: Optional[int] = Field(default=None, ge=0, le=100)
    scam_intent_risk: Optional[int] = Field(default=None, ge=0, le=100)
    synthetic_media_risk: Optional[int] = Field(default=None, ge=0, le=100)
    risk_band: RiskBand = RiskBand.LOW
    band_disclaimer: str = (
        "Prototype risk bands (0-29 Low, 30-59 Moderate, 60-79 High, 80-100 Critical) "
        "are illustrative indicators, not calibrated fraud probabilities. "
        "Absence of warnings is not proof of safety."
    )


class HookTextAnalysisResponse(BaseModel):
    analysis_id: Optional[str] = None
    status: AnalysisStatus = AnalysisStatus.COMPLETED
    persisted: bool = False
    conversation: ConversationExtraction
    pressure: PressureFindingDetail
    trust_manipulation: TrustManipulationDetail
    financial_intent: FinancialIntentDetail
    risk_summary: HookRiskSummary
    findings: List[Finding] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    explanation: str
    analysis_mode: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
