import re
from typing import Any, Dict, List, Optional

import httpx

from backend.core.config import settings
from backend.core.logging import logger
from backend.core.security import AuthenticatedUser
from backend.database.repository import repo
from backend.schemas.approachguard import SMSAnalyzeRequest, WebsiteAnalyzeRequest
from backend.schemas.assistant import (
    GuardianAnalyzeRequest,
    GuardianAnalyzeResponse,
    OutboundCallRequest,
    OutboundCallResponse,
)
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
    phone_ready = bool(api_key and agent_id)
    widget_url = settings.elevenlabs_widget_url.strip() or None
    share_url = settings.elevenlabs_share_url.strip() or (
        f"https://elevenlabs.io/app/talk-to?agent_id={agent_id}" if agent_id else None
    )
    default_phone_masked = (
        _mask_phone(settings.default_registered_phone.strip())
        if settings.default_registered_phone.strip()
        else None
    )

    if not api_key or not agent_id:
        return {
            "status": "unavailable",
            "signed_url": None,
            "widget_url": widget_url,
            "share_url": share_url,
            "phone_calling_configured": False,
            "default_phone_masked": default_phone_masked,
            "reason": (
                "ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID must both be configured to open a live "
                "ElevenLabs voice session or trigger Twilio phone calls."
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
                "agent_id": agent_id,
                "widget_url": widget_url,
                "share_url": share_url,
                "phone_calling_configured": False,
                "default_phone_masked": default_phone_masked,
                "reason": (
                    f"ElevenLabs returned HTTP {resp.status_code}. "
                    "Ensure your ELEVENLABS_API_KEY has Conversational AI (convai_read & convai_write) permissions."
                ),
            }
        data = resp.json()
        return {
            "status": "ready",
            "signed_url": data.get("signed_url"),
            "agent_id": agent_id,
            "widget_url": widget_url,
            "share_url": share_url,
            "phone_calling_configured": phone_ready,
            "default_phone_masked": default_phone_masked,
        }
    except Exception as exc:
        logger.warning("Failed to get ElevenLabs signed URL: %s", exc)
        return {
            "status": "unavailable",
            "signed_url": None,
            "widget_url": widget_url,
            "share_url": share_url,
            "phone_calling_configured": False,
            "default_phone_masked": default_phone_masked,
            "reason": str(exc),
        }


_E164_RE = re.compile(r"^\+[1-9]\d{6,14}$")


def _mask_phone(phone: str) -> str:
    if len(phone) <= 6:
        return "***"
    return f"{phone[:4]}****{phone[-3:]}"


async def _resolve_agent_phone_number_id(api_key: str, agent_id: str) -> Optional[str]:
    configured = settings.elevenlabs_phone_number_id.strip()
    if configured:
        return configured
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                "https://api.elevenlabs.io/v1/convai/phone-numbers",
                headers={"xi-api-key": api_key},
            )
        if resp.status_code != 200:
            return None
        items = resp.json()
        if isinstance(items, list) and items:
            # Prefer a phone number assigned to this agent_id, else first imported Twilio number
            for item in items:
                assigned = item.get("assigned_agent") or {}
                if assigned.get("agent_id") == agent_id and item.get("phone_number_id"):
                    return str(item["phone_number_id"])
            if items[0].get("phone_number_id"):
                return str(items[0]["phone_number_id"])
    except Exception as exc:
        logger.warning("Failed to resolve ElevenLabs phone_number_id: %s", exc)
    return None


async def trigger_guardian_outbound_call(
    req: OutboundCallRequest,
    user: AuthenticatedUser,
) -> OutboundCallResponse:
    """Trigger an outbound Twilio call from FraudShield Guardian via ElevenLabs ConvAI API."""
    api_key = settings.elevenlabs_api_key.strip()
    agent_id = settings.elevenlabs_agent_id.strip()
    target_phone = (req.to_number or settings.default_registered_phone or "").strip()

    if not target_phone:
        raise ValueError(
            "Provide a registered phone number in E.164 format (e.g. +919876543210) "
            "or set DEFAULT_REGISTERED_PHONE in .env."
        )
    if not _E164_RE.match(target_phone):
        raise ValueError("Phone number must be in strict E.164 format (e.g. +919876543210).")

    if not api_key or not agent_id:
        return OutboundCallResponse(
            success=False,
            status="unavailable",
            message="ELEVENLABS_API_KEY and ELEVENLABS_AGENT_ID must be configured before placing a call.",
            to_number_masked=_mask_phone(target_phone),
        )

    phone_number_id = await _resolve_agent_phone_number_id(api_key, agent_id)
    if not phone_number_id:
        return OutboundCallResponse(
            success=False,
            status="unavailable",
            message=(
                "No Twilio phone number is linked to your ElevenLabs account yet. "
                "Import your Twilio number in ElevenLabs -> Phone Numbers or set ELEVENLABS_PHONE_NUMBER_ID in .env."
            ),
            to_number_masked=_mask_phone(target_phone),
        )

    # Ground call context with the user's real latest analysis or incident
    latest_summary = "No prior scan selected."
    latest_risk = "unknown"
    try:
        if req.incident_id:
            inc = await repo.get_incident_with_analyses(user, req.incident_id)
            if inc:
                detail = build_incident_detail_from_record(inc)
                latest_summary = detail.combined_explanation
                latest_risk = str(detail.overall_risk if detail.overall_risk is not None else "unknown")
        else:
            analyses = await repo.list_analyses(user, limit=1)
            if analyses:
                latest_summary = str(analyses[0].get("explanation") or "")[:400]
                latest_risk = str(analyses[0].get("risk_score") or "unknown")
    except Exception:
        pass

    payload = {
        "agent_id": agent_id,
        "agent_phone_number_id": phone_number_id,
        "to_number": target_phone,
        "conversation_initiation_client_data": {
            "dynamic_variables": {
                "user_email": user.email or "user",
                "latest_risk_score": latest_risk,
                "latest_summary": latest_summary,
                "briefing_note": (req.briefing_note or "").strip(),
            }
        },
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.elevenlabs.io/v1/convai/twilio/outbound-call",
                headers={
                    "xi-api-key": api_key,
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if resp.status_code not in (200, 201):
            logger.warning("ElevenLabs Twilio outbound-call error %s: %s", resp.status_code, resp.text[:300])
            return OutboundCallResponse(
                success=False,
                status="failed",
                message=f"ElevenLabs outbound call returned HTTP {resp.status_code}: {resp.text[:200]}",
                to_number_masked=_mask_phone(target_phone),
            )
        body = resp.json()
        return OutboundCallResponse(
            success=bool(body.get("success", True)),
            status="initiated",
            message=str(body.get("message") or "Guardian call initiated to your registered phone."),
            to_number_masked=_mask_phone(target_phone),
            conversation_id=body.get("conversation_id"),
            call_sid=body.get("callSid"),
        )
    except Exception as exc:
        logger.warning("ElevenLabs Twilio outbound-call exception: %s", exc)
        return OutboundCallResponse(
            success=False,
            status="failed",
            message=f"Outbound call request failed: {exc}",
            to_number_masked=_mask_phone(target_phone),
        )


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
