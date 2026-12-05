from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from backend.schemas.common import RiskBand


class IncidentCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    analysis_ids: List[str] = Field(default_factory=list)


class IncidentAttachRequest(BaseModel):
    analysis_id: str


class IncidentTimelineItem(BaseModel):
    analysis_id: str
    cycle_type: str  # "hook" | "approach"
    module_name: str
    input_type: str
    analysis_status: str
    risk_score: Optional[int] = None
    explanation: str
    created_at: str
    signals: List[Dict[str, Any]] = Field(default_factory=list)


class IncidentDetailResponse(BaseModel):
    id: str
    title: str
    status: str
    hook_risk: Optional[int] = None
    approach_risk: Optional[int] = None
    overall_risk: Optional[int] = None
    risk_band: RiskBand = RiskBand.UNAVAILABLE
    timeline: List[IncidentTimelineItem] = Field(default_factory=list)
    hook_findings: List[IncidentTimelineItem] = Field(default_factory=list)
    approach_findings: List[IncidentTimelineItem] = Field(default_factory=list)
    combined_explanation: str
    recommended_actions: List[str] = Field(default_factory=list)
    created_at: str


class IncidentReportResponse(BaseModel):
    incident: IncidentDetailResponse
    report_summary: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    disclaimer: str = (
        "Prototype risk bands (0-29 Low, 30-59 Moderate, 60-79 High, 80-100 Critical) "
        "are illustrative indicators, not calibrated fraud probabilities. "
        "Evidence is grouped strictly by user selection or explicit linkage."
    )
