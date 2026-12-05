import re
from typing import Dict, List, Tuple

from backend.schemas.hookguard import TrustManipulationDetail
from backend.services.llm.base import LLMUnavailableError
from backend.services.llm.nvidia_provider import nvidia_provider
from backend.services.llm.prompt_guard import wrap_untrusted_data

TRUST_ROLES = [
    "family",
    "friend",
    "bank",
    "government",
    "police_or_law_enforcement",
    "customer_support",
    "employer",
    "investment_adviser",
    "other_trusted_org",
]

_TRUST_FALLBACK_PATTERNS: Dict[str, Tuple[re.Pattern[str], int]] = {
    "family": (re.compile(r"\b(it's me|your son|your daughter|mom|dad|uncle|aunt|cousin|new number)\b", re.I), 25),
    "friend": (re.compile(r"\b(old friend|lost my phone|my new number|hey buddy)\b", re.I), 20),
    "bank": (re.compile(r"\b(bank|hdfc|sbi|icici|axis|chase|wellsfargo|card department|kyc|account manager)\b", re.I), 25),
    "government": (re.compile(r"\b(irs|income tax|aadhaar|pan|social security|customs|ministry|tax department)\b", re.I), 28),
    "police_or_law_enforcement": (re.compile(r"\b(police|cyber crime|cyber cell|cbi|fbi|inspector|sheriff|detective)\b", re.I), 30),
    "customer_support": (re.compile(r"\b(customer support|helpdesk|tech support|refund team|amazon|paypal|microsoft)\b", re.I), 22),
    "employer": (re.compile(r"\b(ceo|hr department|your boss|managing director|payroll)\b", re.I), 24),
    "investment_adviser": (re.compile(r"\b(investment adviser|portfolio manager|crypto mentor|trading expert|guaranteed returns)\b", re.I), 25),
}

_TRUST_SYSTEM_PROMPT = f"""You are Trust Manipulation Detection inside FraudShield AI.
Identify impersonation claims or trust-building tactics involving: {", ".join(TRUST_ROLES)}.
CRITICAL RULE: Never claim to establish or verify a real person's identity from voice, face, or text claims alone.

Return ONLY a valid JSON object:
- "impersonated_roles": list from allowed roles above
- "trust_tactics": short phrases describing how trust is being built or exploited
- "evidence_quotes": exact short quotes from the interaction
- "severity_score": integer 0-100
- "explanation": concise evidence-backed explanation.
"""


def deterministic_trust_check(text: str) -> TrustManipulationDetail:
    roles: List[str] = []
    quotes: List[str] = []
    score = 0
    for role, (pattern, weight) in _TRUST_FALLBACK_PATTERNS.items():
        match = pattern.search(text)
        if match:
            roles.append(role)
            quotes.append(match.group(0))
            score += weight
    return TrustManipulationDetail(
        impersonated_roles=roles,
        trust_tactics=["claimed_trusted_identity"] if roles else [],
        evidence_quotes=quotes,
        severity_score=min(score, 100),
        explanation=(
            f"Deterministic fallback identified claimed trusted role(s): {', '.join(roles)}."
            if roles
            else "Deterministic fallback found no explicit trusted-role claims."
        ),
    )


async def analyze_trust_manipulation(text: str, context_notes: str = "") -> Tuple[TrustManipulationDetail, str]:
    payload = wrap_untrusted_data(text, context_notes)
    try:
        raw = await nvidia_provider.analyze_json(_TRUST_SYSTEM_PROMPT, payload)
        roles = [r for r in raw.get("impersonated_roles", []) if r in TRUST_ROLES]
        tactics = [str(t) for t in raw.get("trust_tactics", [])][:10]
        quotes = [str(q) for q in raw.get("evidence_quotes", [])][:10]
        score = max(0, min(100, int(raw.get("severity_score", 0))))
        explanation = str(raw.get("explanation", "")).strip() or "Trust manipulation analysis completed."
        return (
            TrustManipulationDetail(
                impersonated_roles=roles,
                trust_tactics=tactics,
                evidence_quotes=quotes,
                severity_score=score,
                explanation=explanation,
            ),
            "llm_contextual",
        )
    except LLMUnavailableError:
        return deterministic_trust_check(text), "deterministic_fallback"
