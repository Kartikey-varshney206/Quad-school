from typing import List, Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from backend.core.security import AuthenticatedUser
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.approachguard import ApproachAnalysisResponse, WebsiteAnalyzeRequest
from backend.schemas.common import AnalysisStatus, Finding, FindingCategory, SignalQuality
from backend.schemas.hookguard import ApproachContextInput, TextAnalyzeRequest
from backend.services.approachguard.websites.reputation import inspect_url
from backend.services.approachguard.websites.ssrf_fetcher import ssrf_safe_fetch
from backend.services.hookguard.orchestrator import analyze_hook_text
from backend.services.risk_engine.engine import compute_hook_risk_summary


async def analyze_website(
    req: WebsiteAnalyzeRequest,
    user: Optional[AuthenticatedUser] = None,
) -> ApproachAnalysisResponse:
    """Analyze suspicious website URL, redirects, forms, impersonation, and reputation safely."""
    url_info = await inspect_url(req.url)
    indicators = list(url_info.risk_indicators)
    redirect_chain: List[str] = [req.url]
    page_title = ""
    sensitive_forms: List[str] = []
    fetch_note = ""
    visible_excerpt = ""

    try:
        fetched = await ssrf_safe_fetch(req.url)
        redirect_chain = fetched.redirect_chain
        if len(redirect_chain) > 1:
            final_domain = (urlparse(fetched.final_url).hostname or "").lower()
            if final_domain and final_domain != url_info.domain:
                indicators.append(f"Redirects across domains from {url_info.domain} to {final_domain}")

        if fetched.html_snippet:
            soup = BeautifulSoup(fetched.html_snippet, "html.parser")
            if soup.title and soup.title.string:
                page_title = soup.title.string.strip()[:200]

            for form in soup.find_all("form"):
                form_text = form.get_text(" ", strip=True).lower()
                input_names = " ".join(
                    f"{inp.get('name', '')} {inp.get('type', '')} {inp.get('placeholder', '')}"
                    for inp in form.find_all("input")
                ).lower()
                combined = f"{form_text} {input_names}"
                if any(tok in combined for tok in ("password", "otp", "cvv", "pin", "card", "ssn", "aadhaar", "pan")):
                    sensitive_forms.append(form.get("action") or "same-page-form")

            if sensitive_forms:
                indicators.append(
                    f"Page contains {len(sensitive_forms)} form(s) requesting passwords, OTP, PIN, CVV, or ID fields"
                )

            if req.claimed_brand and req.claimed_brand.lower() not in url_info.domain:
                if req.claimed_brand.lower() in (page_title + " " + soup.get_text(" ", strip=True)[:1500]).lower():
                    indicators.append(
                        f"Page references '{req.claimed_brand}' while hosted on unrelated domain '{url_info.domain}'"
                    )

            visible_excerpt = soup.get_text(" ", strip=True)[:1500]
    except ValueError as exc:
        # SSRF / blocked local URL must fail fast with 400 at route layer
        raise
    except Exception as exc:
        fetch_note = f"Live page fetch incomplete ({exc}); evaluated URL & reputation signals."

    approach_score = min(
        100,
        15 * len(url_info.risk_indicators)
        + (25 if sensitive_forms else 0)
        + (25 if url_info.reputation_hits else 0)
        + (10 if len(redirect_chain) > 1 else 0),
    )

    hook_res = None
    if visible_excerpt:
        hook_res = await analyze_hook_text(
            TextAnalyzeRequest(
                text=f"Website Title: {page_title}\nContent Excerpt: {visible_excerpt}",
                relationship_claimed=req.claimed_brand,
                approach_context=ApproachContextInput(
                    channel="website",
                    sender_claim=req.claimed_brand,
                    urls=redirect_chain,
                    summary="; ".join(indicators) or "Website content inspection",
                    approach_risk_score=approach_score,
                ),
            ),
            user=None,
        )

    risk_summary = (
        hook_res.risk_summary
        if hook_res
        else compute_hook_risk_summary(approach_risk=approach_score)
    )

    findings = [
        Finding(
            module_name="approach_website",
            category=FindingCategory.APPROACH_VECTOR,
            description=(
                f"Inspected {url_info.domain} ({len(redirect_chain)} hop(s)). "
                + ("; ".join(indicators) if indicators else "No immediate URL/form anomalies detected.")
            ),
            evidence=indicators or [fetched_url for fetched_url in redirect_chain],
            model_output={
                "approach_risk": approach_score,
                "reputation_status": url_info.reputation_status,
                "sensitive_forms": len(sensitive_forms),
            },
            confidence="contextual",
            uncertainty=fetch_note or "Domain inspection and optional threat feeds are supporting indicators only.",
            signal_quality=SignalQuality.SUFFICIENT if not fetch_note else SignalQuality.DEGRADED,
            recommended_action="Do not enter passwords, OTPs, or payment details; navigate directly via official bookmarks.",
        )
    ]
    if hook_res:
        findings.extend(hook_res.findings)

    explanation = (
        f"Website Analysis for '{url_info.domain}': "
        + ("; ".join(indicators) if indicators else "No strong structural phishing signals detected.")
        + (f" {fetch_note}" if fetch_note else "")
    )

    analysis_id = None
    persisted = False
    if user is not None:
        try:
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="approach",
                module_name="approach_website",
                input_type="url",
                analysis_status=AnalysisStatus.COMPLETED.value,
                risk_score=risk_summary.overall_risk,
                explanation=explanation,
                raw_metadata={"url_info": url_info.model_dump(), "redirects": redirect_chain},
                signals=[
                    {
                        "signal_name": f.module_name,
                        "evidence": "; ".join(f.evidence[:5]),
                        "score": approach_score,
                        "confidence": f.confidence,
                        "quality_status": f.signal_quality.value,
                    }
                    for f in findings
                ],
                incident_id=req.incident_id,
            )
            persisted = analysis_id is not None
        except SupabaseRLSError:
            pass

    return ApproachAnalysisResponse(
        analysis_id=analysis_id,
        channel="website",
        status=AnalysisStatus.COMPLETED,
        persisted=persisted,
        approach_risk=approach_score,
        extracted_urls=[url_info],
        impersonation_claims=[req.claimed_brand] if req.claimed_brand else [],
        hook_analysis=hook_res,
        risk_summary=risk_summary,
        findings=findings,
        recommended_actions=(
            hook_res.recommended_actions
            if hook_res
            else ["Verify the official domain independently before signing in or paying."]
        ),
        explanation=explanation,
        metadata={"page_title": page_title, "redirect_chain": redirect_chain, "sensitive_forms": len(sensitive_forms)},
    )
