from typing import Any, Dict, List

import httpx

from backend.core.config import settings
from backend.core.logging import logger
from backend.core.security import AuthenticatedUser
from backend.database.repository import repo
from backend.schemas.approachguard import SMSAnalyzeRequest, WebsiteAnalyzeRequest
from backend.schemas.assistant import GuardianAnalyzeRequest, GuardianAnalyzeResponse
from backend.schemas.hookguard import TextAnalyzeRequest
from backend.services.approachguard.sms_service import analyze_sms
from backend.services.approachguard.websites.service import analyze_website
from backend.services.hookguard.orchestrator import analyze_hook_text
from backend.services.llm.base import LLMUnavailableError
from backend.services.llm.nvidia_provider import nvidia_provider
from backend.services.llm.prompt_guard import wrap_untrusted_data
from backend.services.risk_engine.incidents import build_incident_detail_from_record

_GUARDIAN_SYSTEM_PROMPT = """You are FRAUDSHIELD GUARDIAN, a calm, reassuring cybersecurity assistant.
Your ONLY job is to explain verified findings already produced by the FraudShield backend in simple, everyday language.

STRICT RULES:
1. NEVER invent risk scores, probabilities, or model results not present in the backend JSON.
2. NEVER claim a person's identity is verified from voice, video, or text claims.
3. NEVER ask the user for OTPs, PINs, CVVs, passwords, or offer to perform payments.
4. Clearly separate confirmed findings from uncertain indicators.
5. Recommend calm, independent verification (e.g., calling a saved official number).

Return ONLY valid JSON with keys:
- "calm_summary": 2-4 simple, reassuring sentences explaining what the backend found and why it matters.
- "confirmed_indicators": list of short strings grounded strictly in backend findings.
- "uncertain_indicators": list of caveats/uncertainties grounded in backend findings.
- "safe_next_steps": list of practical, non-technical steps.
"""


async def get_elevenlabs_signed_session() -> Dict[str, Any]:
    """Issue a short-lived signed URL for ElevenLabs Conversational AI without exposing API key."""
    api_key = settings.elevenlabs_api_key.strip()
    agent_id = settings.elevenlabs_agent_id.strip()
    if not api_key or not agent_id:
        return {
            "status": "unavailable",
            "signed_url": None,
            "reason": (
                "ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID must both be configured to open a live "
                "ElevenLabs voice session. You can still use the grounded backend Guardian chat below."
            ),
        }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                "https://api.elevenlabs.io/v1/convai/conversation/get_signed_url",
                params={"agent_id": agent_id},
                headers={"xi-api-key": api_key},
            )
        if resp.status_code != 200:
            return {
                "status": "unavailable",
                "signed_url": None,
                "reason": f"ElevenLabs returned HTTP {resp.status_code}.",
            }
        data = resp.json()
        return {
            "status": "ready",
            "signed_url": data.get("signed_url"),
            "agent_id": agent_id,
        }
    except Exception as exc:
        logger.warning("Failed to get ElevenLabs signed URL: %s", exc)
        return {"status": "unavailable", "signed_url": None, "reason": str(exc)}


async def run_guardian_assistant(
    req: GuardianAnalyzeRequest,
    user: AuthenticatedUser,
) -> GuardianAnalyzeResponse:
    """Execute actual backend analysis and translate structured results via FraudShield Guardian."""
    backend_payload: Dict[str, Any] = {}
    confirmed: List[str] = []
    uncertain: List[str] = []
    fallback_steps: List[str] = []
    fallback_summary = ""

    if req.action == "analyze_website":
        target_url = (req.url or req.query).strip()
        res = await analyze_website(WebsiteAnalyzeRequest(url=target_url, incident_id=req.incident_id), user=user)
        backend_payload = res.model_dump(mode="json")
        confirmed = [f.description for f in res.findings[:3]]
        uncertain = [f.uncertainty for f in res.findings if f.uncertainty][:2]
        fallback_steps = res.recommended_actions
        fallback_summary = (
            f"I ran a safe check on that website. Overall prototype risk is {res.risk_summary.overall_risk}/100 "
            f"({res.risk_summary.risk_band.value}). {res.explanation}"
        )
    elif req.action == "analyze_sms":
        res = await analyze_sms(SMSAnalyzeRequest(text=req.query, incident_id=req.incident_id), user=user)
        backend_payload = res.model_dump(mode="json")
        confirmed = [f.description for f in res.findings[:3]]
        uncertain = [f.uncertainty for f in res.findings if f.uncertainty][:2]
        fallback_steps = res.recommended_actions
        fallback_summary = (
            f"I checked that SMS message with ApproachGuard and HookGuard. Overall prototype risk is "
            f"{res.risk_summary.overall_risk}/100 ({res.risk_summary.risk_band.value})."
        )
    elif req.action == "get_incident_report" and req.incident_id:
        record = await repo.get_incident_with_analyses(user, req.incident_id)
        if not record:
            return GuardianAnalyzeResponse(
                action_executed=req.action,
                calm_summary="I could not find that incident under your account.",
                safe_next_steps=["Select an existing incident or run a new HookGuard analysis first."],
            )
        detail = build_incident_detail_from_record(record)
        backend_payload = detail.model_dump(mode="json")
        confirmed = [f"{item.module_name}: {item.explanation}" for item in detail.timeline[:4]]
        uncertain = ["Prototype risk bands are illustrative indicators, not calibrated fraud probabilities."]
        fallback_steps = detail.recommended_actions
        fallback_summary = detail.combined_explanation
    elif req.action == "get_latest_analysis":
        analyses = await repo.list_analyses(user, limit=1)
        if not analyses:
            return GuardianAnalyzeResponse(
                action_executed=req.action,
                calm_summary="No prior analyses exist on your account yet. Paste a suspicious message or upload media to check it.",
                safe_next_steps=["Run a HookGuard analysis on the message or recording you received."],
            )
        latest = analyses[0]
        backend_payload = latest
        confirmed = [f"{latest.get('module_name')}: {latest.get('explanation')}"]
        uncertain = ["Always verify identity independently through an official saved number."]
        fallback_steps = ["Do not share OTPs, PINs, or transfer money based on unverified requests."]
        fallback_summary = f"Your most recent check ({latest.get('module_name')}) reported: {latest.get('explanation')}"
    else:
        res = await analyze_hook_text(
            TextAnalyzeRequest(text=req.query, incident_id=req.incident_id),
            user=user,
        )
        backend_payload = res.model_dump(mode="json")
        confirmed = [f.description for f in res.findings if (f.model_output or {}).get("severity_score", 0) > 0]
        uncertain = [res.risk_summary.band_disclaimer]
        fallback_steps = res.recommended_actions
        fallback_summary = (
            f"Take a calm pause. HookGuard found a {res.risk_summary.risk_band.value} risk level "
            f"({res.risk_summary.hook_risk}/100). {res.explanation}"
        )

    # Optionally polish calm wording via NVIDIA NIM strictly grounded in backend_payload
    try:
        compact_context = {
            "action": req.action,
            "summary_note": fallback_summary,
            "confirmed": confirmed[:5],
            "uncertain": uncertain[:3],
            "recommended_actions": fallback_steps[:4],
        }
        llm_out = await nvidia_provider.analyze_json(
            _GUARDIAN_SYSTEM_PROMPT,
            wrap_untrusted_data(str(compact_context)),
        )
        return GuardianAnalyzeResponse(
            action_executed=req.action,
            calm_summary=str(llm_out.get("calm_summary") or fallback_summary),
            confirmed_indicators=[str(x) for x in llm_out.get("confirmed_indicators", confirmed)][:6],
            uncertain_indicators=[str(x) for x in llm_out.get("uncertain_indicators", uncertain)][:4],
            safe_next_steps=[str(x) for x in llm_out.get("safe_next_steps", fallback_steps)][:5],
            backend_data=backend_payload,
        )
    except LLMUnavailableError:
        return GuardianAnalyzeResponse(
            action_executed=req.action,
            calm_summary=fallback_summary,
            confirmed_indicators=confirmed,
            uncertain_indicators=uncertain,
            safe_next_steps=fallback_steps,
            backend_data=backend_payload,
        )
