import re
from typing import Dict, List, Tuple

from backend.schemas.hookguard import FinancialIntentDetail
from backend.services.llm.base import LLMUnavailableError
from backend.services.llm.nvidia_provider import nvidia_provider
from backend.services.llm.prompt_guard import wrap_untrusted_data

FINANCIAL_INTENTS = [
    "money_transfer",
    "upi_payment",
    "bank_account_instructions",
    "otp_request",
    "pin_cvv_request",
    "password_credential_request",
    "remote_access_installation",
    "account_access_request",
    "suspicious_investment",
]

_FINANCIAL_FALLBACK_PATTERNS: Dict[str, Tuple[re.Pattern[str], int]] = {
    "money_transfer": (re.compile(r"\b(send money|transfer|wire|neft|rtgs|imps|gift card|crypto wallet|processing fee|deposit)\b", re.I), 30),
    "upi_payment": (re.compile(r"\b(upi|gpay|phonepe|paytm|qr code|collect request|@ok[a-z]+|@ybl|@ibl)\b", re.I), 30),
    "bank_account_instructions": (re.compile(r"\b(account number|ifsc|routing number|iban|beneficiary|safe account)\b", re.I), 28),
    "otp_request": (re.compile(r"\b(otp|one[- ]time password|verification code|6[- ]digit code|sms code)\b", re.I), 40),
    "pin_cvv_request": (re.compile(r"\b(pin|cvv|cvc|atm pin|upi pin|card expiry)\b", re.I), 45),
    "password_credential_request": (re.compile(r"\b(password|passcode|login details|secret phrase|seed phrase|recovery phrase)\b", re.I), 40),
    "remote_access_installation": (re.compile(r"\b(anydesk|teamviewer|quicksupport|rustdesk|screen share|remote access|install app|apk)\b", re.I), 42),
    "account_access_request": (re.compile(r"\b(log in|unlock your account|share access|grant permission|authorize login)\b", re.I), 25),
    "suspicious_investment": (re.compile(r"\b(guaranteed profit|double your money|daily returns|trading signal|vip group|roi)\b", re.I), 28),
}

_FINANCIAL_SYSTEM_PROMPT = f"""You are Financial Intent Detection inside FraudShield AI.
Identify whether the interaction asks for or steers toward any of: {", ".join(FINANCIAL_INTENTS)}.
NEVER instruct or ask the user to enter confidential credentials or perform transactions.

Return ONLY a valid JSON object:
- "detected_intents": list from allowed intents above
- "evidence_quotes": exact short quotes showing the financial/credential request
- "severity_score": integer 0-100
- "explanation": concise evidence-backed explanation.
"""


def deterministic_financial_check(text: str) -> FinancialIntentDetail:
    intents: List[str] = []
    quotes: List[str] = []
    score = 0
    for intent, (pattern, weight) in _FINANCIAL_FALLBACK_PATTERNS.items():
        match = pattern.search(text)
        if match:
            intents.append(intent)
            quotes.append(match.group(0))
            score += weight
    return FinancialIntentDetail(
        detected_intents=intents,
        evidence_quotes=quotes,
        severity_score=min(score, 100),
        explanation=(
            f"Deterministic fallback detected {len(intents)} financial/credential intent indicator(s)."
            if intents
            else "Deterministic fallback found no explicit financial or credential requests."
        ),
    )


async def analyze_financial_intent(text: str, context_notes: str = "") -> Tuple[FinancialIntentDetail, str]:
    payload = wrap_untrusted_data(text, context_notes)
    try:
        raw = await nvidia_provider.analyze_json(_FINANCIAL_SYSTEM_PROMPT, payload)
        intents = [i for i in raw.get("detected_intents", []) if i in FINANCIAL_INTENTS]
        quotes = [str(q) for q in raw.get("evidence_quotes", [])][:10]
        score = max(0, min(100, int(raw.get("severity_score", 0))))
        explanation = str(raw.get("explanation", "")).strip() or "Financial intent analysis completed."
        return (
            FinancialIntentDetail(
                detected_intents=intents,
                evidence_quotes=quotes,
                severity_score=score,
                explanation=explanation,
            ),
            "llm_contextual",
        )
    except LLMUnavailableError:
        return deterministic_financial_check(text), "deterministic_fallback"
