from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class GuardianAnalyzeRequest(BaseModel):
    action: Literal["analyze_text", "analyze_sms", "analyze_website", "get_incident_report", "get_latest_analysis"] = "analyze_text"
    query: str = Field(..., min_length=2, max_length=15000)
    url: Optional[str] = None
    incident_id: Optional[str] = None


class GuardianAnalyzeResponse(BaseModel):
    guardian_name: str = "FraudShield Guardian"
    action_executed: str
    calm_summary: str
    confirmed_indicators: List[str] = Field(default_factory=list)
    uncertain_indicators: List[str] = Field(default_factory=list)
    safe_next_steps: List[str] = Field(default_factory=list)
    backend_data: Optional[Dict[str, Any]] = None
    guardrails_enforced: List[str] = Field(
        default_factory=lambda: [
            "No invented scores or ungrounded claims",
            "Never verifies identity from voice or face",
            "Never asks for OTP, PIN, CVV, or passwords",
            "Never executes financial transactions",
        ]
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
