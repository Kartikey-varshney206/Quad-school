import re
from typing import Tuple

from backend.schemas.hookguard import (
    ConversationExtraction,
    FinancialIntentDetail,
    PressureFindingDetail,
    TrustManipulationDetail,
)
from backend.services.hookguard.financial_intent.service import (
    FINANCIAL_INTENTS,
    deterministic_financial_check,
)
from backend.services.hookguard.pressure.service import (
    PRESSURE_DIMENSIONS,
    _deterministic_pressure_check,
)
from backend.services.hookguard.trust.service import (
    TRUST_ROLES,
    deterministic_trust_check,
)
from backend.services.llm.base import LLMUnavailableError
from backend.services.llm.nvidia_provider import nvidia_provider
from backend.services.llm.prompt_guard import wrap_untrusted_data

_CONVERSATION_SYSTEM_PROMPT = f"""You are the HookGuard Conversation Intelligence engine inside FraudShield AI.
Perform deep contextual analysis of the interaction (not keyword-only matching).

You must extract and evaluate four sections:
1. "conversation":
   - "people_mentioned": list of person names or relational references
   - "organizations_mentioned": list of banks, agencies, companies, or apps mentioned
   - "important_claims": key factual or emergency claims made by the speaker
   - "requests_and_instructions": concrete actions the recipient is asked to take
2. "pressure":
   - "triggered_dimensions": list from [{", ".join(PRESSURE_DIMENSIONS)}]
   - "evidence_quotes": exact short quotes from the interaction triggering pressure warnings
   - "severity_score": integer 0-100
   - "explanation": explain WHICH parts triggered pressure warnings and WHY
3. "trust_manipulation":
   - "impersonated_roles": list from [{", ".join(TRUST_ROLES)}]
   - "trust_tactics": tactics used to exploit trust
   - "evidence_quotes": exact short quotes
   - "severity_score": integer 0-100
   - "explanation": explain trust/impersonation cues (NEVER claim identity is verified)
4. "financial_intent":
   - "detected_intents": list from [{", ".join(FINANCIAL_INTENTS)}]
   - "evidence_quotes": exact short quotes
   - "severity_score": integer 0-100
   - "explanation": explain financial or credential requests

Also include a top-level "overall_explanation" string summarizing the interaction concisely and objectively.
Return ONLY valid JSON matching these keys.
"""


def _deterministic_conversation_extract(text: str) -> ConversationExtraction:
    orgs = re.findall(r"\b(?:RBI|SBI|HDFC|ICICI|Axis|IRS|FBI|CBI|Paytm|PhonePe|GPay|Google Pay|WhatsApp|Amazon|PayPal|Microsoft|AnyDesk|TeamViewer)\b", text, re.I)
    claims = [s.strip() for s in re.split(r"[.!?\n]+", text) if len(s.strip()) > 12][:5]
    requests = [
        s.strip()
        for s in re.split(r"[.!?\n]+", text)
        if re.search(r"\b(send|transfer|pay|share|click|install|call|verify|confirm|don't tell)\b", s, re.I)
    ][:5]
    return ConversationExtraction(
        people_mentioned=[],
        organizations_mentioned=sorted(set(orgs)),
        important_claims=claims,
        requests_and_instructions=requests,
    )


async def run_conversation_pipeline(
    text: str,
    context_notes: str = "",
) -> Tuple[
    ConversationExtraction,
    PressureFindingDetail,
    TrustManipulationDetail,
    FinancialIntentDetail,
    str,
    str,
]:
    """Run unified HookGuard Conversation Intelligence + Pressure + Trust + Financial Intent."""
    payload = wrap_untrusted_data(text, context_notes)
    try:
        raw = await nvidia_provider.analyze_json(_CONVERSATION_SYSTEM_PROMPT, payload)

        conv_raw = raw.get("conversation") or {}
        conversation = ConversationExtraction(
            people_mentioned=[str(x) for x in conv_raw.get("people_mentioned", [])][:15],
            organizations_mentioned=[str(x) for x in conv_raw.get("organizations_mentioned", [])][:15],
            important_claims=[str(x) for x in conv_raw.get("important_claims", [])][:10],
            requests_and_instructions=[str(x) for x in conv_raw.get("requests_and_instructions", [])][:10],
        )

        p_raw = raw.get("pressure") or {}
        pressure = PressureFindingDetail(
            triggered_dimensions=[d for d in p_raw.get("triggered_dimensions", []) if d in PRESSURE_DIMENSIONS],
            evidence_quotes=[str(q) for q in p_raw.get("evidence_quotes", [])][:10],
            severity_score=max(0, min(100, int(p_raw.get("severity_score", 0)))),
            explanation=str(p_raw.get("explanation", "")).strip() or "No manipulation pressure details returned.",
        )

        t_raw = raw.get("trust_manipulation") or {}
        trust = TrustManipulationDetail(
            impersonated_roles=[r for r in t_raw.get("impersonated_roles", []) if r in TRUST_ROLES],
            trust_tactics=[str(t) for t in t_raw.get("trust_tactics", [])][:10],
            evidence_quotes=[str(q) for q in t_raw.get("evidence_quotes", [])][:10],
            severity_score=max(0, min(100, int(t_raw.get("severity_score", 0)))),
            explanation=str(t_raw.get("explanation", "")).strip() or "No trust manipulation details returned.",
        )

        f_raw = raw.get("financial_intent") or {}
        financial = FinancialIntentDetail(
            detected_intents=[i for i in f_raw.get("detected_intents", []) if i in FINANCIAL_INTENTS],
            evidence_quotes=[str(q) for q in f_raw.get("evidence_quotes", [])][:10],
            severity_score=max(0, min(100, int(f_raw.get("severity_score", 0)))),
            explanation=str(f_raw.get("explanation", "")).strip() or "No financial intent details returned.",
        )

        overall_explanation = (
            str(raw.get("overall_explanation", "")).strip()
            or f"Pressure ({pressure.severity_score}/100), Trust ({trust.severity_score}/100), Financial Intent ({financial.severity_score}/100)."
        )
        return conversation, pressure, trust, financial, overall_explanation, "llm_contextual"

    except LLMUnavailableError:
        conversation = _deterministic_conversation_extract(text)
        pressure = _deterministic_pressure_check(text)
        trust = deterministic_trust_check(text)
        financial = deterministic_financial_check(text)
        explanation = (
            "NVIDIA NIM LLM provider was unavailable; ran deterministic fallback inspection. "
            f"{pressure.explanation} {trust.explanation} {financial.explanation}"
        )
        return conversation, pressure, trust, financial, explanation, "deterministic_fallback"
