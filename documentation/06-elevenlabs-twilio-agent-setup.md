# FraudShield Guardian — ElevenLabs + Twilio Calling Agent Setup Guide

This guide explains how to connect your **ElevenLabs Agent**, **Twilio Phone Number**, **Widget / Shareable Workspace URL**, and **Registered Phone** so clicking **"Call My Phone Now"** in FraudShield AI rings your phone directly.

---

## 1. Create the Agent in ElevenLabs

1. Log in to [ElevenLabs Conversational AI](https://elevenlabs.io/app/conversational-ai).
2. Click **+ Create Agent** -> choose **Blank Agent** -> name it **`FraudShield Guardian`**.
3. Paste this **System Prompt**:

```text
You are FRAUDSHIELD GUARDIAN, a calm, reassuring cybersecurity assistant helping a user evaluate a potential scam.
Use the dynamic variables provided at call start:
- Latest Risk Score: {{latest_risk_score}}
- Latest Summary: {{latest_summary}}
- User Briefing Note: {{briefing_note}}

STRICT RULES:
1. Speak calmly, warmly, and in simple everyday language.
2. Explain confirmed indicators separately from uncertain indicators.
3. NEVER invent risk scores or model findings that were not produced by the backend.
4. NEVER claim a person's identity is verified from their voice or video appearance.
5. NEVER ask the user for OTPs, PINs, CVVs, passwords, or offer to execute financial transactions.
6. Always recommend independent verification using an official saved phone number or trusted contact.
```

4. *(Optional Server Tool)* If your FastAPI backend is deployed publicly (e.g., on Render), add a **Server Tool** in the agent settings pointing `POST` to `https://<your-backend-domain>/api/assistant/analyze` so the agent can run live checks mid-call.
5. Copy the **Agent ID** (`agent_...`) from the top of the agent page.
6. Under the **Widget** / **Share** tab of your agent:
   - Copy the **Shareable Workspace URL** (`https://elevenlabs.io/app/talk-to?agent_id=...`) into `ELEVENLABS_SHARE_URL=`.
   - Copy your **Widget URL** (if enabled) into `ELEVENLABS_WIDGET_URL=`.

---

## 2. Import Your Twilio Number into ElevenLabs

1. In ElevenLabs, open **Conversational AI -> Phone Numbers**.
2. Click **Import Phone Number -> Twilio**.
3. Enter your **Twilio Phone Number** (E.164 format, e.g. `+1...` or `+91...`), your **Twilio Account SID**, and your **Twilio Auth Token**.
4. Assign **`FraudShield Guardian`** to that phone number.
5. Copy the generated **Phone Number ID** (`phnum_...`) shown in ElevenLabs.

> **Twilio Trial Account Note:** If your Twilio account is on a free trial, make sure your personal/registered destination phone number is **verified** in Twilio Console -> **Phone Numbers -> Manage -> Verified Caller IDs**, otherwise Twilio blocks outbound trial calls.

---

## 3. Fill These Fields in `d:\scamlence\.env`

```env
ELEVENLABS_API_KEY=your-elevenlabs-api-key
ELEVENLABS_AGENT_ID=agent_xxxxxxxxxxxxxxxxx
ELEVENLABS_PHONE_NUMBER_ID=phnum_xxxxxxxxxxxxxxxxx
DEFAULT_REGISTERED_PHONE=+91XXXXXXXXXX
ELEVENLABS_WIDGET_URL=
ELEVENLABS_SHARE_URL=https://elevenlabs.io/app/talk-to?agent_id=agent_xxxxxxxxxxxxxxxxx
```

*(If `ELEVENLABS_PHONE_NUMBER_ID` is left blank, the backend automatically queries ElevenLabs `/v1/convai/phone-numbers` and picks the Twilio number assigned to your `ELEVENLABS_AGENT_ID`.)*

---

## 4. Using the "Call My Phone Now" Button

1. Open **FraudShield Guardian** in the web app.
2. Enter your registered phone number in E.164 format (or leave blank to use `DEFAULT_REGISTERED_PHONE`) and optionally add a brief context note.
3. Click **Call My Phone Now** -> FastAPI calls `POST https://api.elevenlabs.io/v1/convai/twilio/outbound-call`, and your registered phone rings from your Twilio number with **FraudShield Guardian** on the line.
