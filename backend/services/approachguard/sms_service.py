from typing import Optional

from backend.core.security import AuthenticatedUser
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.approachguard import ApproachAnalysisResponse, SMSAnalyzeRequest
from backend.schemas.common import AnalysisStatus, Finding, FindingCategory, SignalQuality
from backend.schemas.hookguard import ApproachContextInput, TextAnalyzeRequest
from backend.services.approachguard.identity.service import detect_initial_impersonation
from backend.services.approachguard.websites.reputation import extract_urls_from_text, inspect_url
from backend.services.hookguard.orchestrator import analyze_hook_text


async def analyze_sms(
    req: SMSAnalyzeRequest,
    user: Optional[AuthenticatedUser] = None,
) -> ApproachAnalysisResponse:
    """Analyze suspicious SMS text, URLs, payment requests, and impersonation; feed HookGuard."""
    urls = extract_urls_from_text(req.text)
    url_results = [await inspect_url(u) for u in urls]
    claims = detect_initial_impersonation(req.text)

    url_indicators = sum(len(u.risk_indicators) for u in url_results)
    rep_hits = sum(len(u.reputation_hits) for u in url_results)
    approach_score = min(100, 15 * url_indicators + 25 * rep_hits + 15 * len(claims) + (10 if urls else 0))

    summary = (
        f"SMS from '{req.sender_id or 'unknown'}' containing {len(urls)} URL(s)"
        + (f" and impersonation claims ({', '.join(claims)})" if claims else "")
    )
    hook_res = await analyze_hook_text(
        TextAnalyzeRequest(
            text=req.text,
            relationship_claimed=req.sender_id,
            approach_context=ApproachContextInput(
                channel="sms",
                sender_claim=req.sender_id,
                urls=urls,
                summary=summary,
                approach_risk_score=approach_score,
            ),
        ),
        user=None,
    )

    findings = [
        Finding(
            module_name="approach_sms",
            category=FindingCategory.APPROACH_VECTOR,
            description=summary,
            evidence=[*urls, *claims] or [req.text[:160]],
            model_output={"approach_risk": approach_score, "urls_found": len(urls)},
            confidence="contextual",
            uncertainty="SMS header/sender IDs can be spoofed; URL checks are supporting indicators.",
            signal_quality=SignalQuality.SUFFICIENT,
            recommended_action="Never tap links in unexpected SMS messages; check directly in your official app.",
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
                module_name="approach_sms",
                input_type="text",
                analysis_status=AnalysisStatus.COMPLETED.value,
                risk_score=hook_res.risk_summary.overall_risk,
                explanation=hook_res.explanation,
                raw_metadata={"urls": [u.model_dump() for u in url_results], "claims": claims},
                signals=[
                    {
                        "signal_name": f.module_name,
                        "evidence": "; ".join(f.evidence[:5]),
                        "score": approach_score if f.module_name == "approach_sms" else None,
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
        channel="sms",
        status=AnalysisStatus.COMPLETED,
        persisted=persisted,
        approach_risk=approach_score,
        extracted_urls=url_results,
        impersonation_claims=claims,
        hook_analysis=hook_res,
        risk_summary=hook_res.risk_summary,
        findings=findings,
        recommended_actions=hook_res.recommended_actions,
        explanation=f"{summary}. {hook_res.explanation}",
    )
