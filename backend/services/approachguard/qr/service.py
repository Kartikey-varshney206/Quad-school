from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from backend.core.security import AuthenticatedUser
from backend.database.repository import SupabaseRLSError, repo
from backend.schemas.approachguard import (
    ApproachAnalysisResponse,
    QRDecodeResult,
    URLInspectionResult,
)
from backend.schemas.common import AnalysisStatus, Finding, FindingCategory, SignalQuality
from backend.schemas.hookguard import ApproachContextInput, TextAnalyzeRequest
from backend.services.approachguard.qr.decoder import decode_qr_bytes
from backend.services.approachguard.websites.reputation import inspect_url
from backend.services.hookguard.orchestrator import analyze_hook_text
from backend.services.risk_engine.engine import compute_hook_risk_summary


async def analyze_qr_image(
    raw_bytes: bytes,
    *,
    incident_id: Optional[str] = None,
    user: Optional[AuthenticatedUser] = None,
) -> ApproachAnalysisResponse:
    """Decode QR locally, inspect URL/UPI payment payload, and forward context to HookGuard."""
    payloads = decode_qr_bytes(raw_bytes)
    if not payloads:
        qr_res = QRDecodeResult(decoded=False, payload_type="unknown")
        risk_summary = compute_hook_risk_summary(approach_risk=None)
        return ApproachAnalysisResponse(
            channel="qr",
            status=AnalysisStatus.INCONCLUSIVE,
            approach_risk=None,
            qr=qr_res,
            risk_summary=risk_summary,
            recommended_actions=["Could not decode a QR code from the image. Try a clearer, uncropped photo."],
            explanation="No QR code payload could be decoded from the supplied image.",
        )

    primary = payloads[0]
    lowered = primary.lower()
    upi_params: Dict[str, str] = {}
    url_inspections: List[URLInspectionResult] = []
    indicators: List[str] = []
    payload_type = "text"

    if lowered.startswith("upi://"):
        payload_type = "upi"
        parsed = urlparse(primary)
        qs = parse_qs(parsed.query)
        upi_params = {k: v[0] for k, v in qs.items() if v}
        indicators.append(
            f"UPI payment QR targeting payee '{upi_params.get('pa', 'unknown')}' "
            f"(name: '{upi_params.get('pn', 'unspecified')}', amount: '{upi_params.get('am', 'open')}')."
        )
        indicators.append(
            "Reminder: Scanning a UPI QR initiates an OUTGOING payment—you never scan a QR to receive money or refunds."
        )
    elif lowered.startswith(("http://", "https://")):
        payload_type = "url"
        u_info = await inspect_url(primary)
        url_inspections.append(u_info)
        indicators.extend(u_info.risk_indicators)
    else:
        indicators.append(f"Decoded raw QR text payload ({len(primary)} chars).")

    approach_score = 0
    if payload_type == "upi":
        approach_score = 55
    elif url_inspections:
        approach_score = min(100, 20 * len(url_inspections[0].risk_indicators) + (25 if url_inspections[0].reputation_hits else 0))

    hook_res = await analyze_hook_text(
        TextAnalyzeRequest(
            text=f"QR Code Payload ({payload_type}): {primary}\nDetails: {'; '.join(indicators)}",
            approach_context=ApproachContextInput(
                channel="qr",
                urls=[u.url for u in url_inspections],
                summary="; ".join(indicators),
                approach_risk_score=approach_score,
            ),
        ),
        user=None,
    )

    findings = [
        Finding(
            module_name="approach_qr",
            category=FindingCategory.APPROACH_VECTOR,
            description=f"Decoded {payload_type.upper()} QR payload locally without opening destination.",
            evidence=[primary, *indicators],
            model_output={"payload_type": payload_type, "approach_risk": approach_score},
            confidence="factual_decode",
            uncertainty="Decoded payload inspection only; destination was never visited.",
            signal_quality=SignalQuality.SUFFICIENT,
            recommended_action="Never scan a QR code to receive money or verify an account.",
        ),
        *hook_res.findings,
    ]

    qr_res = QRDecodeResult(
        decoded=True,
        payloads=payloads,
        payload_type=payload_type,
        upi_params=upi_params,
        url_inspections=url_inspections,
    )
    explanation = f"QR Code Analysis ({payload_type.upper()}): " + "; ".join(indicators)

    analysis_id = None
    persisted = False
    if user is not None:
        try:
            analysis_id = await repo.save_analysis_with_signals(
                user,
                cycle_type="approach",
                module_name="approach_qr",
                input_type="qr_image",
                analysis_status=AnalysisStatus.COMPLETED.value,
                risk_score=hook_res.risk_summary.overall_risk,
                explanation=explanation,
                raw_metadata={"qr": qr_res.model_dump()},
                signals=[
                    {
                        "signal_name": f.module_name,
                        "evidence": "; ".join(f.evidence[:5]),
                        "score": approach_score if f.module_name == "approach_qr" else None,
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
        channel="qr",
        status=AnalysisStatus.COMPLETED,
        persisted=persisted,
        approach_risk=approach_score,
        extracted_urls=url_inspections,
        qr=qr_res,
        hook_analysis=hook_res,
        risk_summary=hook_res.risk_summary,
        findings=findings,
        recommended_actions=hook_res.recommended_actions,
        explanation=explanation,
    )
