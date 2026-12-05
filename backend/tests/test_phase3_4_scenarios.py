import io
import math
import struct
import wave

import numpy as np
import pytest
import zxingcpp
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from backend.core.security import AuthenticatedUser, get_current_user
from backend.main import app
from backend.services.risk_engine.incidents import (
    build_incident_detail_from_record,
    generate_incident_report,
)


@pytest.fixture
def authed_client():
    fake_user = AuthenticatedUser(
        id="00000000-0000-0000-0000-000000000001",
        email="tester@fraudshield.local",
        display_name="Tester",
        access_token="test-token",
    )
    app.dependency_overrides[get_current_user] = lambda: fake_user
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def _make_wav_bytes(duration_sec: float = 4.1, sr: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(int(duration_sec * sr)):
            val = int(9000 * math.sin(2.0 * math.pi * 240.0 * i / sr))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _make_qr_png_bytes(payload: str) -> bytes:
    barcode = zxingcpp.create_barcode(payload, zxingcpp.BarcodeFormat.QRCode)
    mat = zxingcpp.write_barcode_to_image(barcode, scale=6)
    img = Image.fromarray(np.array(mat)).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_ad_png_bytes(lines: list[str]) -> bytes:
    img = Image.new("RGB", (900, 320), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    y = 30
    for line in lines:
        draw.text((30, y), line, fill=(0, 0, 0))
        y += 60
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_scenario_b_fake_bank_call(authed_client: TestClient):
    resp = authed_client.post(
        "/api/approach/analyze/call",
        files={"file": ("bank_call.wav", _make_wav_bytes(), "audio/wav")},
        data={"claimed_caller": "HDFC Bank Fraud Team"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["channel"] == "call"
    assert body["approach_risk"] is not None
    assert any("hdfc" in c.lower() for c in body["impersonation_claims"])


def test_scenario_c_whatsapp_and_sms_scams(authed_client: TestClient):
    wa_resp = authed_client.post(
        "/api/approach/analyze/whatsapp",
        data={
            "text": (
                "CONGRATULATIONS! You won Rs 25,00,000 WhatsApp Lottery Prize! "
                "Pay Rs 2,500 processing fee urgently at http://bit.ly/claim-prize-now"
            ),
            "sender_label": "WhatsApp Prize Desk",
        },
    )
    assert wa_resp.status_code == 200
    wa = wa_resp.json()
    assert wa["channel"] == "whatsapp"
    assert wa["approach_risk"] >= 20
    assert wa["risk_summary"]["overall_risk"] >= 45
    assert len(wa["extracted_urls"]) == 1
    assert wa["extracted_urls"][0]["is_shortener"] is True

    sms_resp = authed_client.post(
        "/api/approach/analyze/sms",
        json={
            "text": "URGENT SBI KYC suspended! Update PAN & OTP at http://sbi-kyc-verify.xyz/login",
            "sender_id": "SBI-ALERT",
        },
    )
    assert sms_resp.status_code == 200
    sms = sms_resp.json()
    assert sms["channel"] == "sms"
    assert sms["approach_risk"] >= 30


def test_scenario_d_fake_website_and_ssrf_block(authed_client: TestClient):
    ssrf_resp = authed_client.post(
        "/api/approach/analyze/website",
        json={"url": "http://127.0.0.1:8000/api/health"},
    )
    assert ssrf_resp.status_code == 400

    # Public suspicious lookalike domain (unreachable DNS or heuristic still evaluated safely)
    site_resp = authed_client.post(
        "/api/approach/analyze/website",
        json={
            "url": "http://sbi-kyc-verify-login.xyz/account",
            "claimed_brand": "SBI Bank",
        },
    )
    # Either 400 if unresolvable in offline DNS or 200 if inspected; check cleanly
    if site_resp.status_code == 200:
        assert site_resp.json()["approach_risk"] >= 20


def test_scenario_e_fake_advertisement_ocr(authed_client: TestClient):
    ad_png = _make_ad_png_bytes(
        [
            "GUARANTEED 200% DAILY RETURN TRADING VIP",
            "JOIN NOW AND SEND RS 5000 TO http://bit.ly/vip-roi",
        ]
    )
    resp = authed_client.post(
        "/api/approach/analyze/advertisement",
        files={"screenshot": ("ad.png", ad_png, "image/png")},
        data={"caption_text": "Guaranteed 200% daily ROI"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["channel"] == "advertisement"
    assert body["ocr"] is not None
    assert body["approach_risk"] >= 25


def test_qr_upi_local_decode_without_execution(authed_client: TestClient):
    upi_payload = "upi://pay?pa=frauddesk@okaxis&pn=LotteryClaim&am=4999&cu=INR"
    qr_bytes = _make_qr_png_bytes(upi_payload)
    resp = authed_client.post(
        "/api/approach/analyze/qr",
        files={"image": ("qr.png", qr_bytes, "image/png")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["qr"]["decoded"] is True
    assert body["qr"]["payload_type"] == "upi"
    assert body["qr"]["upi_params"]["pa"] == "frauddesk@okaxis"
    assert "never" in body["qr"]["safety_notice"].lower()
    assert body["approach_risk"] >= 50


def test_incident_manager_timeline_and_combined_report():
    fake_record = {
        "id": "inc-1",
        "title": "Fake Bank Call + WhatsApp Link",
        "status": "open",
        "created_at": "2026-12-05T12:00:00Z",
        "analyses": [
            {
                "id": "a1",
                "cycle_type": "approach",
                "module_name": "approach_sms",
                "input_type": "text",
                "analysis_status": "completed",
                "risk_score": 60,
                "explanation": "Phishing SMS link detected.",
                "created_at": "2026-12-05T12:01:00Z",
                "analysis_signals": [],
            },
            {
                "id": "a2",
                "cycle_type": "hook",
                "module_name": "hookguard_text",
                "input_type": "text",
                "analysis_status": "completed",
                "risk_score": 88,
                "explanation": "Urgency + OTP demand detected.",
                "created_at": "2026-12-05T12:02:00Z",
                "analysis_signals": [],
            },
        ],
    }
    detail = build_incident_detail_from_record(fake_record)
    assert detail.hook_risk == 88
    assert detail.approach_risk == 60
    assert detail.overall_risk >= 75
    assert len(detail.timeline) == 2
    assert len(detail.hook_findings) == 1
    assert len(detail.approach_findings) == 1

    report = generate_incident_report(detail)
    assert "HookGuard Risk (Primary): 88/100" in report.report_summary
    assert "ApproachGuard Risk (Supporting): 60/100" in report.report_summary


def test_fraudshield_guardian_grounded_and_session(authed_client: TestClient):
    sess = authed_client.get("/api/assistant/session")
    assert sess.status_code == 200
    assert sess.json()["status"] in {"ready", "unavailable"}

    resp = authed_client.post(
        "/api/assistant/analyze",
        json={
            "action": "analyze_text",
            "query": "This is CBI police, stay on video call, do not tell family, transfer Rs 20,000 now.",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["guardian_name"] == "FraudShield Guardian"
    assert len(body["calm_summary"]) > 10
    assert len(body["safe_next_steps"]) >= 1
    assert "backend_data" in body and body["backend_data"] is not None


def test_guardian_outbound_call_validation_and_unavailable(authed_client: TestClient):
    # Reject invalid non-E.164 numbers
    bad_resp = authed_client.post(
        "/api/assistant/call",
        json={"to_number": "9876543210"},
    )
    assert bad_resp.status_code == 400

    # Valid E.164 returns explicit unavailable when ELEVENLABS_AGENT_ID is not yet set
    resp = authed_client.post(
        "/api/assistant/call",
        json={"to_number": "+919876543210", "briefing_note": "Testing Guardian call"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["to_number_masked"] == "+919****210"
    assert body["status"] in {"initiated", "unavailable", "failed"}
