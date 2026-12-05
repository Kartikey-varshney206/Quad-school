from typing import Any, Dict, List, Optional

from backend.core.security import AuthenticatedUser
from backend.database.repository import repo
from backend.schemas.incident import (
    IncidentDetailResponse,
    IncidentReportResponse,
    IncidentTimelineItem,
)
from backend.services.risk_engine.engine import compute_hook_risk_summary, score_to_band


def build_incident_detail_from_record(record: Dict[str, Any]) -> IncidentDetailResponse:
    """Compute chronological timeline, separate Hook/Approach risk, and combined explanation."""
    raw_analyses = record.get("analyses") or []

    timeline: List[IncidentTimelineItem] = []
    hook_findings: List[IncidentTimelineItem] = []
    approach_findings: List[IncidentTimelineItem] = []

    hook_scores: List[int] = []
    approach_scores: List[int] = []

    for a in raw_analyses:
        item = IncidentTimelineItem(
            analysis_id=str(a["id"]),
            cycle_type=str(a["cycle_type"]),
            module_name=str(a["module_name"]),
            input_type=str(a["input_type"]),
            analysis_status=str(a["analysis_status"]),
            risk_score=a.get("risk_score"),
            explanation=str(a.get("explanation") or ""),
            created_at=str(a.get("created_at") or ""),
            signals=a.get("analysis_signals") or [],
        )
        timeline.append(item)
        if item.cycle_type == "hook":
            hook_findings.append(item)
            if item.risk_score is not None:
                hook_scores.append(int(item.risk_score))
        else:
            approach_findings.append(item)
            if item.risk_score is not None:
                approach_scores.append(int(item.risk_score))

    hook_risk: Optional[int] = max(hook_scores) if hook_scores else record.get("hook_risk")
    approach_risk: Optional[int] = max(approach_scores) if approach_scores else record.get("approach_risk")

    if hook_risk is not None and approach_risk is not None:
        overall_risk = min(100, round(0.75 * hook_risk + 0.25 * approach_risk) if hook_risk >= approach_risk else min(100, hook_risk + round(0.30 * approach_risk)))
    elif hook_risk is not None:
        overall_risk = hook_risk
    elif approach_risk is not None:
        overall_risk = approach_risk
    else:
        overall_risk = record.get("overall_risk")

    if not timeline:
        combined_explanation = "No analyses have been attached to this incident yet."
    else:
        parts = []
        if hook_findings:
            parts.append(f"HookGuard recorded {len(hook_findings)} primary manipulation/media item(s) (Hook Risk: {hook_risk if hook_risk is not None else 'N/A'}/100).")
        if approach_findings:
            parts.append(f"ApproachGuard recorded {len(approach_findings)} entry-vector item(s) (Approach Risk: {approach_risk if approach_risk is not None else 'N/A'}/100).")
        combined_explanation = " ".join(parts)

    actions = [
        "Verify any claimed caller, relative, or bank representative independently via a saved official number.",
        "Do not share OTPs, PINs, CVVs, passwords, or install remote-access software.",
    ]
    if overall_risk is not None and overall_risk >= 60:
        actions.append("If credentials were shared or money was sent, contact your bank and cybercrime helpline immediately.")

    return IncidentDetailResponse(
        id=str(record["id"]),
        title=str(record["title"]),
        status=str(record.get("status", "open")),
        hook_risk=hook_risk,
        approach_risk=approach_risk,
        overall_risk=overall_risk,
        risk_band=score_to_band(overall_risk),
        timeline=timeline,
        hook_findings=hook_findings,
        approach_findings=approach_findings,
        combined_explanation=combined_explanation,
        recommended_actions=actions,
        created_at=str(record.get("created_at") or ""),
    )


async def recompute_and_persist_incident(
    user: AuthenticatedUser, incident_id: str
) -> Optional[IncidentDetailResponse]:
    record = await repo.get_incident_with_analyses(user, incident_id)
    if not record:
        return None
    detail = build_incident_detail_from_record(record)
    await repo.update_incident_scores(
        user,
        incident_id,
        hook_risk=detail.hook_risk,
        approach_risk=detail.approach_risk,
        overall_risk=detail.overall_risk,
    )
    return detail


def generate_incident_report(detail: IncidentDetailResponse) -> IncidentReportResponse:
    summary_lines = [
        f"Incident: {detail.title} (Status: {detail.status})",
        f"Overall Prototype Risk: {detail.overall_risk if detail.overall_risk is not None else 'N/A'}/100 ({detail.risk_band.value.upper()})",
        f"HookGuard Risk (Primary): {detail.hook_risk if detail.hook_risk is not None else 'N/A'}/100",
        f"ApproachGuard Risk (Supporting): {detail.approach_risk if detail.approach_risk is not None else 'N/A'}/100",
        detail.combined_explanation,
    ]
    return IncidentReportResponse(
        incident=detail,
        report_summary="\n".join(summary_lines),
    )
