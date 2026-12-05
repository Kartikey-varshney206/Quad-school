from typing import Optional

from backend.schemas.common import Finding, FindingCategory, SignalQuality
from backend.schemas.hookguard import ApproachContextInput


def format_approach_context_note(ctx: Optional[ApproachContextInput]) -> str:
    """Convert optional ApproachGuard context into a clean supplemental text block for HookGuard."""
    if ctx is None:
        return ""
    lines = []
    if ctx.channel:
        lines.append(f"Approach Channel: {ctx.channel}")
    if ctx.sender_claim:
        lines.append(f"Sender Claim: {ctx.sender_claim}")
    if ctx.urls:
        lines.append(f"Observed URLs: {', '.join(ctx.urls[:10])}")
    if ctx.summary:
        lines.append(f"Approach Summary: {ctx.summary}")
    return "\n".join(lines)


def build_approach_finding(ctx: Optional[ApproachContextInput]) -> Optional[Finding]:
    """Produce a standardized ApproachGuard context finding when Approach context is supplied."""
    if ctx is None:
        return None
    evidence = []
    if ctx.channel:
        evidence.append(f"channel={ctx.channel}")
    if ctx.sender_claim:
        evidence.append(f"sender_claim={ctx.sender_claim}")
    evidence.extend(ctx.urls[:5])
    if ctx.summary:
        evidence.append(ctx.summary[:300])

    return Finding(
        module_name="approach_context_adapter",
        category=FindingCategory.APPROACH_VECTOR,
        description=ctx.summary or "Supporting entry-point context provided from ApproachGuard.",
        evidence=evidence,
        model_output={"approach_risk_score": ctx.approach_risk_score} if ctx.approach_risk_score is not None else None,
        confidence="contextual",
        uncertainty="Approach context supports HookGuard assessment and does not alone establish scam intent.",
        signal_quality=SignalQuality.SUFFICIENT if evidence else SignalQuality.DEGRADED,
        recommended_action="Cross-check sender channel and links independently before responding.",
    )
