from typing import List, Optional

from backend.schemas.common import RiskBand
from backend.schemas.hookguard import (
    FinancialIntentDetail,
    HookRiskSummary,
    PressureFindingDetail,
    TrustManipulationDetail,
)


def score_to_band(score: Optional[int]) -> RiskBand:
    """Map 0-100 prototype indicator score to illustrative risk bands."""
    if score is None:
        return RiskBand.UNAVAILABLE
    if score < 30:
        return RiskBand.LOW
    if score < 60:
        return RiskBand.MODERATE
    if score < 80:
        return RiskBand.HIGH
    return RiskBand.CRITICAL


def compute_scam_intent_risk(
    pressure: Optional[PressureFindingDetail],
    trust: Optional[TrustManipulationDetail],
    financial: Optional[FinancialIntentDetail],
) -> Optional[int]:
    """Explainable aggregation for HookGuard scam-intent modules (not naive averaging).

    Uses the dominant high-risk signal plus bounded corroboration bonuses when multiple
    manipulation dimensions align (e.g., urgency + authority impersonation + OTP/payment ask).
    """
    scores = [
        s
        for s in (
            pressure.severity_score if pressure else None,
            trust.severity_score if trust else None,
            financial.severity_score if financial else None,
        )
        if s is not None
    ]
    if not scores:
        return None

    primary = max(scores)
    secondary_sum = sum(scores) - primary
    corroboration_bonus = round(0.22 * secondary_sum)

    # Extra weight when credential/money demand co-occurs with pressure or impersonation
    high_risk_combo = (
        financial is not None
        and financial.severity_score >= 40
        and ((pressure and pressure.severity_score >= 30) or (trust and trust.severity_score >= 30))
    )
    combo_boost = 8 if high_risk_combo else 0

    return max(0, min(100, primary + corroboration_bonus + combo_boost))


def compute_hook_risk_summary(
    *,
    pressure: Optional[PressureFindingDetail] = None,
    trust: Optional[TrustManipulationDetail] = None,
    financial: Optional[FinancialIntentDetail] = None,
    synthetic_media_risk: Optional[int] = None,
    approach_risk: Optional[int] = None,
) -> HookRiskSummary:
    """Combine HookGuard scam intent, optional synthetic media, and optional Approach context."""
    scam_intent_risk = compute_scam_intent_risk(pressure, trust, financial)

    if scam_intent_risk is not None and synthetic_media_risk is not None:
        hook_risk = min(
            100,
            max(scam_intent_risk, synthetic_media_risk)
            + round(0.25 * min(scam_intent_risk, synthetic_media_risk)),
        )
    elif scam_intent_risk is not None:
        hook_risk = scam_intent_risk
    else:
        hook_risk = synthetic_media_risk

    if hook_risk is not None and approach_risk is not None:
        # Hook-first: hook_risk drives the assessment; approach_risk adds supporting corroboration
        overall_risk = min(100, round(0.75 * hook_risk + 0.25 * approach_risk) if hook_risk >= approach_risk else min(100, hook_risk + round(0.30 * approach_risk)))
    elif hook_risk is not None:
        overall_risk = hook_risk
    else:
        overall_risk = approach_risk

    return HookRiskSummary(
        hook_risk=hook_risk,
        approach_risk=approach_risk,
        overall_risk=overall_risk,
        scam_intent_risk=scam_intent_risk,
        synthetic_media_risk=synthetic_media_risk,
        risk_band=score_to_band(overall_risk),
    )


def generate_recommendations(
    pressure: Optional[PressureFindingDetail],
    trust: Optional[TrustManipulationDetail],
    financial: Optional[FinancialIntentDetail],
    synthetic_media_risk: Optional[int] = None,
) -> List[str]:
    """Generate concrete, calm, non-technical protective next steps."""
    actions: List[str] = []

    if financial and financial.detected_intents:
        actions.append(
            "Do NOT share OTPs, PINs, CVVs, passwords, or install remote-access software, and pause any payment or transfer."
        )
    if trust and trust.impersonated_roles:
        actions.append(
            "Verify the caller or sender independently using an official phone number from your bank card/website or a trusted family contact—never a number provided in the suspicious message."
        )
    if pressure and pressure.triggered_dimensions:
        actions.append(
            "Take a pause before acting. Urgency, threats, or secrecy demands are classic manipulation tactics; consult a trusted person before taking action."
        )
    if synthetic_media_risk is not None and synthetic_media_risk >= 50:
        actions.append(
            "Media shows elevated synthetic-manipulation indicators. Confirm identity out-of-band (e.g., call back on a saved number or ask a shared personal verification question)."
        )
    if not actions:
        actions.append(
            "No major manipulation signals were triggered in this text, though absence of warnings does not guarantee safety. Stay cautious and verify unexpected requests independently."
        )

    return actions
