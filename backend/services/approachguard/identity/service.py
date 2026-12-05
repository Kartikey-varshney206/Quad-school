import re
from typing import List

IMPERSONATION_PATTERNS = [
    ("bank", re.compile(r"\b(sbi|hdfc|icici|axis|kotak|chase|bank of america|wells fargo|rbi|kyc team|bank support)\b", re.I)),
    ("government_or_tax", re.compile(r"\b(income tax|irs|aadhaar|pan card|customs|trai|ministry|gov\.in)\b", re.I)),
    ("law_enforcement", re.compile(r"\b(police|cyber cell|cyber crime|cbi|fbi|enforcement|court notice)\b", re.I)),
    ("payment_or_ecommerce", re.compile(r"\b(paytm|phonepe|gpay|paypal|amazon|flipkart|whatsapp support)\b", re.I)),
    ("prize_or_lottery", re.compile(r"\b(lottery|prize winner|lucky draw|reward claim|jackpot|gift voucher)\b", re.I)),
]


def detect_initial_impersonation(text: str) -> List[str]:
    """Extract initial brand or authority impersonation claims from Approach text."""
    claims: List[str] = []
    for label, pat in IMPERSONATION_PATTERNS:
        m = pat.search(text or "")
        if m:
            claims.append(f"{label}: '{m.group(0)}'")
    return claims
