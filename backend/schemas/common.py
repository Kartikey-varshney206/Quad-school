from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AnalysisStatus(str, Enum):
    COMPLETED = "completed"
    INCONCLUSIVE = "inconclusive"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class SignalQuality(str, Enum):
    SUFFICIENT = "sufficient"
    DEGRADED = "degraded"
    INSUFFICIENT = "insufficient"
    UNAVAILABLE = "unavailable"


class RiskBand(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"
    UNAVAILABLE = "unavailable"


class FindingCategory(str, Enum):
    SYNTHETIC_MEDIA = "synthetic_media"
    SCAM_INTENT = "scam_intent"
    APPROACH_VECTOR = "approach_vector"


class Finding(BaseModel):
    """Standardized evidence-backed finding produced by any FraudShield module."""

    module_name: str
    category: FindingCategory
    description: str
    evidence: List[str] = Field(default_factory=list)
    model_output: Optional[Dict[str, Any]] = None
    confidence: str = "moderate"
    uncertainty: str = ""
    signal_quality: SignalQuality = SignalQuality.SUFFICIENT
    recommended_action: str = "Verify independently through a trusted channel."
