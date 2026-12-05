import re
from typing import Dict, List, Tuple

from backend.schemas.hookguard import PressureFindingDetail
from backend.services.llm.base import LLMUnavailableError
from backend.services.llm.nvidia_provider import nvidia_provider
from backend.services.llm.prompt_guard import wrap_untrusted_data

PRESSURE_DIMENSIONS = [
    "urgency_and_time_pressure",
    "threats_and_intimidation",
    "fear_based_manipulation",
    "emotional_blackmail",
    "secrecy_demands",
    "authority_pressure",
    "bypass_normal_verification",
    "repeated_pressure_after_hesitation",
    "family_emergency_manipulation",
    "isolate_from_trusted_people",
]

_FALLBACK_PATTERNS: Dict[str, Tuple[re.Pattern[str], int]] = {
    "urgency_and_time_pressure": (
        re.compile(r"\b(immediately|right now|urgent|within \d+ (?:minutes?|hours?)|expire[sd]?|act fast|hurry|last chance)\b", re.I),
        18,
    ),
    "threats_and_intimidation": (
        re.compile(r"\b(arrest|warrant|legal action|court|police case|suspend(?:ed)?|block(?:ed)?|freeze|penalt(?:y|ies))\b", re.I),
        22,
    ),
    "fear_based_manipulation": (
        re.compile(r"\b(compromised|hacked|unauthorized|fraudulent activity|danger|accident|hospital|icu|jail)\b", re.I),
        18,
    ),
    "emotional_blackmail": (
        re.compile(r"\b(if you care|don't you trust me|only you can help|please don't let me down|begging you)\b", re.I),
        18,
    ),
    "secrecy_demands": (
        re.compile(r"\b(keep this secret|don't tell anyone|do not tell|confidential|between us|stay on the line)\b", re.I),
        22,
    ),
    "authority_pressure": (
        re.compile(r"\b(officer|inspector|cyber cell|rbi|income tax|customs|fraud department|compliance team|court order)\b", re.I),
        18,
    ),
    "bypass_normal_verification": (
        re.compile(r"\b(no need to call|skip verification|don't check|do not visit the branch|just confirm here)\b", re.I),
        22,
    ),
    "repeated_pressure_after_hesitation": (
        re.compile(r"\b(i already told you|stop asking|why are you hesitating|just do it now|no time to explain)\b", re.I),
        18,
    ),
    "family_emergency_manipulation": (
        re.compile(r"\b(mom|dad|son|daughter|brother|sister|relative|family).{0,40}\b(accident|hospital|bail|stuck|emergency|stranded)\b", re.I),
        24,
    ),
    "isolate_from_trusted_people": (
        re.compile(r"\b(don't tell (?:your )?(?:parents|family|husband|wife|friends|bank)|hang up on no one|do not consult)\b", re.I),
        24,
    ),
}

_PRESSURE_SYSTEM_PROMPT = f"""You are PressureGuard inside FraudShield AI.
Analyze the contextual meaning of the interaction (not mere keywords) for psychological pressure and social-engineering tactics across these dimensions:
{", ".join(PRESSURE_DIMENSIONS)}.

Return ONLY a valid JSON object with keys:
- "triggered_dimensions": list of strings from the allowed dimensions above
- "evidence_quotes": list of exact short quotes from the interaction that demonstrate each triggered tactic
- "severity_score": integer 0-100 reflecting contextual manipulation severity
- "explanation": concise, evidence-backed explanation of why these parts of the interaction create manipulation risk.
"""


def _deterministic_pressure_check(text: str) -> PressureFindingDetail:
    triggered: List[str] = []
    evidence: List[str] = []
    score = 0
    for dim, (pattern, weight) in _FALLBACK_PATTERNS.items():
        match = pattern.search(text)
        if match:
            triggered.append(dim)
            evidence.append(match.group(0))
            score += weight
    capped = min(score, 100)
    explanation = (
        f"Deterministic fallback detected {len(triggered)} pressure indicator(s) while LLM contextual engine was unavailable."
        if triggered
        else "Deterministic fallback found no explicit pressure phrases (LLM contextual engine unavailable)."
    )
    return PressureFindingDetail(
        triggered_dimensions=triggered,
        evidence_quotes=evidence,
        severity_score=capped,
        explanation=explanation,
    )


async def analyze_pressure(text: str, context_notes: str = "") -> Tuple[PressureFindingDetail, str]:
    """Run contextual PressureGuard analysis; returns (detail, analysis_mode)."""
    payload = wrap_untrusted_data(text, context_notes)
    try:
        raw = await nvidia_provider.analyze_json(_PRESSURE_SYSTEM_PROMPT, payload)
        dims = [d for d in raw.get("triggered_dimensions", []) if d in PRESSURE_DIMENSIONS]
        quotes = [str(q) for q in raw.get("evidence_quotes", [])][:10]
        score = max(0, min(100, int(raw.get("severity_score", 0))))
        explanation = str(raw.get("explanation", "")).strip() or "Contextual pressure analysis completed."
        return (
            PressureFindingDetail(
                triggered_dimensions=dims,
                evidence_quotes=quotes,
                severity_score=score,
                explanation=explanation,
            ),
            "llm_contextual",
        )
    except LLMUnavailableError:
        return _deterministic_pressure_check(text), "deterministic_fallback"
