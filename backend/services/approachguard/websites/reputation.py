import base64
import ipaddress
import re
from typing import List
from urllib.parse import urlparse

import httpx

from backend.core.config import settings
from backend.core.logging import logger
from backend.schemas.approachguard import URLInspectionResult

URL_REGEX = re.compile(r"https?://[^\s<>\"'()]+", re.IGNORECASE)

SHORTENER_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "ow.ly",
    "rb.gy",
    "cutt.ly",
    "is.gd",
    "shorturl.at",
    "tiny.cc",
}

SUSPICIOUS_TLDS = {".xyz", ".top", ".click", ".tk", ".ml", ".ga", ".cf", ".zip", ".mov", ".gq", ".work"}

PHISH_KEYWORDS = (
    "kyc",
    "verify",
    "update-bank",
    "secure-login",
    "reward",
    "claim-prize",
    "refund",
    "sbi",
    "hdfc",
    "icici",
    "axis",
    "rbi",
    "income-tax",
    "paytm",
    "phonepe",
    "paypal",
    "amazon",
)


def extract_urls_from_text(text: str) -> List[str]:
    found = URL_REGEX.findall(text or "")
    cleaned: List[str] = []
    for u in found:
        u_clean = u.rstrip(".,;:!?)]}")
        if u_clean not in cleaned:
            cleaned.append(u_clean)
    return cleaned[:20]


async def check_url_reputation(url: str) -> tuple[str, List[str]]:
    """Query configured threat-reputation feeds (Google Safe Browsing / VirusTotal)."""
    hits: List[str] = []
    sources_checked = 0

    gsb_key = settings.google_safe_browsing_api_key.strip()
    if gsb_key:
        sources_checked += 1
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    f"https://safebrowsing.googleapis.com/v4/threatMatches:find?key={gsb_key}",
                    json={
                        "client": {"clientId": "fraudshield-ai", "clientVersion": "0.1.0"},
                        "threatInfo": {
                            "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE"],
                            "platformTypes": ["ANY_PLATFORM"],
                            "threatEntryTypes": ["URL"],
                            "threatEntries": [{"url": url}],
                        },
                    },
                )
            if resp.status_code == 200:
                matches = resp.json().get("matches") or []
                for m in matches:
                    hits.append(f"Google Safe Browsing: {m.get('threatType', 'THREAT')}")
        except Exception as exc:
            logger.warning("Google Safe Browsing lookup error: %s", exc)

    vt_key = settings.virustotal_api_key.strip()
    if vt_key:
        sources_checked += 1
        try:
            url_id = base64.urlsafe_b64encode(url.encode("utf-8")).decode("ascii").rstrip("=")
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    f"https://www.virustotal.com/api/v3/urls/{url_id}",
                    headers={"x-apikey": vt_key},
                )
            if resp.status_code == 200:
                stats = (
                    resp.json()
                    .get("data", {})
                    .get("attributes", {})
                    .get("last_analysis_stats", {})
                )
                malicious = int(stats.get("malicious", 0))
                suspicious = int(stats.get("suspicious", 0))
                if malicious > 0 or suspicious > 0:
                    hits.append(f"VirusTotal: {malicious} malicious, {suspicious} suspicious")
        except Exception as exc:
            logger.warning("VirusTotal lookup error: %s", exc)

    if sources_checked == 0:
        return "unavailable", []
    return ("flagged" if hits else "clean"), hits


async def inspect_url(url: str) -> URLInspectionResult:
    """Analyze URL structure, shorteners, suspicious TLDs, keywords, and optional reputation."""
    parsed = urlparse(url.strip())
    domain = (parsed.hostname or "").lower()
    scheme = (parsed.scheme or "").lower()
    indicators: List[str] = []

    if scheme == "http":
        indicators.append("Unencrypted HTTP URL (no TLS)")

    is_shortener = domain in SHORTENER_DOMAINS
    if is_shortener:
        indicators.append(f"URL shortener domain ({domain}) hides final destination")

    has_ip_host = False
    try:
        ipaddress.ip_address(domain)
        has_ip_host = True
        indicators.append("Uses raw IP address instead of a registered domain")
    except ValueError:
        pass

    suspicious_tld = any(domain.endswith(tld) for tld in SUSPICIOUS_TLDS)
    if suspicious_tld:
        indicators.append("Uses high-abuse or non-standard TLD")

    if domain.count("-") >= 3 or domain.count(".") >= 4:
        indicators.append("Excessive hyphens or subdomains typical of lookalike domains")

    lowered = url.lower()
    matched_kw = [kw for kw in PHISH_KEYWORDS if kw in lowered]
    if matched_kw:
        indicators.append(f"Contains high-risk lure keywords: {', '.join(matched_kw[:4])}")

    rep_status, rep_hits = await check_url_reputation(url)
    if rep_hits:
        indicators.extend(rep_hits)

    return URLInspectionResult(
        url=url,
        domain=domain,
        scheme=scheme,
        is_shortener=is_shortener,
        has_ip_host=has_ip_host,
        suspicious_tld=suspicious_tld,
        reputation_status=rep_status,
        reputation_hits=rep_hits,
        risk_indicators=indicators,
    )
