import re
from typing import Optional

from backend.core.security import AuthenticatedUser
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.approachguard import ApproachAnalysisResponse
from backend.schemas.common import AnalysisStatus, Finding, FindingCategory, SignalQuality
from backend.schemas.hookguard import ApproachContextInput, TextAnalyzeRequest
from backend.services.approachguard.identity.service import detect_initial_impersonation
from backend.services.approachguard.ocr import extract_text_from_image_bytes
from backend.services.approachguard.websites.reputation import extract_urls_from_text, inspect_url
from backend.services.hookguard.orchestrator import analyze_hook_text
from backend.services.risk_engine.engine import compute_hook_risk_summary

UNREALISTIC_AD_PATTERNS = re.compile(
    r"\b(\d{2,4}%\s*(?:return|profit|roi|daily|weekly|monthly)|guaranteed\s+(?:profit|returns|income)|"
    r"double\s+your\s+money|risk[- ]?free\s+trading|vip\s+trading\s+group|join\s+telegram|limited\s+slots)\b",
    re.I,
)


async def analyze_advertisement(
    screenshot_bytes: bytes,
    *,
    caption_text: Optional[str] = None,
    incident_id: Optional[str] = None,
    user: Optional[AuthenticatedUser] = None,
) -> ApproachAnalysisResponse:
    """Extract ad screenshot text via OCR and check for unrealistic claims, fake brands, and payment links."""
    ocr_res = await extract_text_from_image_bytes(screenshot_bytes)
    combined = "\n".join(p for p in (ocr_res.extracted_text, caption_text or "") if p.strip()).strip()

    if not combined:
        return ApproachAnalysisResponse(
            channel="advertisement",
            status=AnalysisStatus.INCONCLUSIVE,
            ocr=ocr_res,
            risk_summary=compute_hook_risk_summary(approach_risk=None),
            recommended_actions=["Could not extract readable text from the advertisement screenshot."],
            explanation="OCR could not extract text from the advertisement image.",
        )

    urls = extract_urls_from_text(combined)
    url_results = [await inspect_url(u) for u in urls]
    claims = detect_initial_impersonation(combined)
    unrealistic_matches = UNREALISTIC_AD_PATTERNS.findall(combined)

    approach_score = min(
        100,
        25 * (1 if unrealistic_matches else 0)
        + 15 * len(claims)
        + 15 * sum(len(u.risk_indicators) for u in url_results)
        + (10 if urls else 0),
    )

    hook_res = await analyze_hook_text(
        TextAnalyzeRequest(
            text=combined,
            approach_context=ApproachContextInput(
                channel="advertisement",
                urls=urls,
                summary=f"Ad OCR ({ocr_res.engine_used}): {len(unrealistic_matches)} unrealistic claim(s), {len(urls)} link(s)",
                approach_risk_score=approach_score,
            ),
        ),
        user=None,
    )

    findings = [
        Finding(
            module_name="approach_advertisement",
            category=FindingCategory.APPROACH_VECTOR,
            description=(
                f"Advertisement screenshot analyzed via {ocr_res.engine_used}. "
                + (
                    f"Unrealistic financial claims found: {', '.join(unrealistic_matches[:4])}."
                    if unrealistic_matches
                    else "Checked extracted ad text and links."
                )
            ),
            evidence=[*unrealistic_matches[:4], *urls, *claims] or [combined[:160]],
            model_output={"approach_risk": approach_score, "ocr_engine": ocr_res.engine_used},
            confidence="contextual",
            uncertainty="OCR-extracted advertisement inspection is supporting context.",
            signal_quality=SignalQuality.SUFFICIENT,
            recommended_action="Never invest or pay through links in unsolicited social media ads.",
        ),
        *hook_res.findings,
    ]

    analysis_id = None
    persisted = False
    if user is not None:
        try:
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="approach",
                module_name="approach_advertisement",
                input_type="screenshot",
                analysis_status=AnalysisStatus.COMPLETED.value,
                risk_score=hook_res.risk_summary.overall_risk,
                explanation=hook_res.explanation,
                raw_metadata={"ocr": ocr_res.model_dump(), "unrealistic_matches": unrealistic_matches},
                signals=[
                    {
                        "signal_name": f.module_name,
                        "evidence": "; ".join(f.evidence[:5]),
                        "score": approach_score if f.module_name == "approach_advertisement" else None,
                        "confidence": f.confidence,
                        "quality_status": f.signal_quality.value,
                    }
                    for f in findings
                ],
                incident_id=incident_id,
            )
            persisted = analysis_id is not None
        except SupabaseRLSError:
            pass

    return ApproachAnalysisResponse(
        analysis_id=analysis_id,
        channel="advertisement",
        status=AnalysisStatus.COMPLETED,
        persisted=persisted,
        approach_risk=approach_score,
        extracted_urls=url_results,
        ocr=ocr_res,
        impersonation_claims=claims,
        hook_analysis=hook_res,
        risk_summary=hook_res.risk_summary,
        findings=findings,
        recommended_actions=hook_res.recommended_actions,
        explanation=f"Advertisement Analysis: {hook_res.explanation}",
    )
