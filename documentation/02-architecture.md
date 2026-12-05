# FraudShield AI — Technical Architecture

**Design Principle:** *Hook-first intelligence. Supporting approach detection. Evidence-backed Central Risk Engine.*

---

## 1. High-Level System Architecture

```text
+-----------------------------------------------------------------------------+
|                         FRONTEND (React + Vite + TS)                        |
|  Dashboard (Hook-first) | HookGuard | ApproachGuard | Incidents | Guardian  |
+--------------------------------------+--------------------------------------+
                                       | HTTPS + Supabase JWT
                                       v
+-----------------------------------------------------------------------------+
|                        FASTAPI BACKEND (Source of Truth)                    |
|                                                                             |
|  +-----------------------------------------------------------------------+  |
|  |                    HOOKGUARD ORCHESTRATOR (Primary)                   |  |
|  |  - Media Intelligence (AASIST Voice + Video Deepfake Classifier)      |  |
|  |  - BioShield (rPPG: POS / CHROM + Signal Quality Assessment)          |  |
|  |  - Conversation Intelligence (Entities, Claims, Requests)             |  |
|  |  - PressureGuard (Urgency, Threats, Fear, Secrecy, Authority)         |  |
|  |  - Trust Manipulation Detection (Family, Bank, Gov, Police, Support)  |  |
|  |  - Financial Intent Detection (Transfers, UPI, OTP, PIN, Remote App)  |  |
|  |  - Approach Context Adapter (Consumes optional ApproachGuard context) |  |
|  +-----------------------------------+-----------------------------------+  |
|                                      |                                      |
|  +-----------------------------------v-----------------------------------+  |
|  |                 APPROACHGUARD SERVICES (Supporting)                   |  |
|  |  Call | SMS | WhatsApp | Website (SSRF-safe) | Advertisement | QR     |  |
|  +-----------------------------------+-----------------------------------+  |
|                                      |                                      |
|  +-----------------------------------v-----------------------------------+  |
|  |                            SHARED SERVICES                            |  |
|  |  Central Risk Engine | Incident Manager | Evidence Manager            |  |
|  |  Analysis History    | Recommendation Engine                          |  |
|  +-----------------------------------+-----------------------------------+  |
|                                      |                                      |
|  +-----------------------------------v-----------------------------------+  |
|  |               CONVERSATIONAL LAYER (FraudShield Guardian)             |  |
|  |  ElevenLabs Agents + Tool Endpoints (/api/assistant/analyze)          |  |
|  +-----------------------------------------------------------------------+  |
+--------------------------------------+--------------------------------------+
                                       |
            +--------------------------+--------------------------+
            v                          v                          v
+-----------------------+  +-----------------------+  +-----------------------+
|   Supabase Platform   |  |  Configurable LLM     |  |  Local ML / CV / OCR  |
| - PostgreSQL + RLS    |  | - NVIDIA NIM          |  | - PyTorch (AASIST)    |
| - Supabase Auth       |  |   (OpenAI-compatible) |  | - Video Deepfake Model|
| - Private Storage     |  | - Prompt-Injection    |  | - MediaPipe + OpenCV  |
|   (Signed URLs)       |  |   Sanitization        |  | - rPPG (POS/CHROM)    |
+-----------------------+  +-----------------------+  +-----------------------+
```

### Architectural Rules
1. **HookGuard Independence:** HookGuard operates completely standalone without ApproachGuard input.
2. **ApproachGuard Supporting Role:** ApproachGuard analyzes entry points (calls, SMS, WhatsApp, websites, ads, QR) and passes normalized contextual evidence via the **Approach Context Adapter** to HookGuard and the Central Risk Engine.
3. **Backend as Single Source of Truth:** All scoring, inference, OCR, QR decoding, URL inspection, and risk aggregation happen on FastAPI. The frontend never fabricates scores or performs client-side risk math.
4. **Explicit Uncertainty:** Unavailable models, insufficient signal quality (e.g., low-light/compressed video for rPPG), or uncalibrated scores return explicit `unavailable` or `inconclusive` statuses rather than invented numbers.
5. **Separation of Concerns:** Synthetic-media detection (audio/video deepfake, rPPG) is tracked separately from scam-intent detection (PressureGuard, Trust Manipulation, Financial Intent).

---

## 2. Backend Module Layout (`backend/`)

```text
backend/
├── main.py                              # FastAPI app, CORS, rate-limiter, healthcheck
├── core/
│   ├── config.py                        # Pydantic Settings (env-based secrets)
│   ├── security.py                      # Supabase JWT verification, upload validation, SSRF guard
│   └── logging.py                       # Structured logging (redacting PII/secrets)
├── schemas/
│   ├── common.py                        # Finding, Signal, QualityStatus, RiskBand enums
│   ├── hookguard.py                     # Text, Audio, Video, Pressure, Financial schemas
│   ├── approachguard.py                 # Call, SMS, WhatsApp, Website, Ad, QR schemas
│   ├── risk.py                          # HookRisk, ApproachRisk, OverallRisk schemas
│   ├── incident.py                      # Incident, TimelineItem, Report schemas
│   └── assistant.py                     # ElevenLabs Guardian request/response schemas
├── database/
│   ├── client.py                        # Supabase client & Postgres helpers
│   ├── migrations/
│   │   └── 001_initial_schema.sql       # Tables, indexes, triggers, RLS policies
│   └── storage.py                       # Ephemeral temp files + consent-gated signed URLs
├── api/
│   ├── routes_hook.py                   # /api/hook/analyze/*
│   ├── routes_approach.py               # /api/approach/analyze/*
│   ├── routes_incidents.py              # /api/incidents/*
│   ├── routes_assistant.py              # /api/assistant/analyze
│   └── routes_user.py                   # History, Trusted Circle, Privacy/Deletion, Settings
└── services/
    ├── llm/
    │   ├── base.py                      # Abstract LLMProvider interface
    │   ├── nvidia_provider.py           # NVIDIA NIM OpenAI-compatible client
    │   └── prompt_guard.py              # Untrusted-input framing & injection defense
    ├── hookguard/
    │   ├── orchestrator.py              # Primary HookGuard coordinator
    │   ├── conversation.py              # Entity/claim/request extraction pipeline
    │   ├── context_adapter.py           # Normalizes ApproachGuard context into HookGuard
    │   ├── pressure/service.py          # PressureGuard contextual analyzer
    │   ├── trust/service.py             # Trust Manipulation Detection
    │   ├── financial_intent/service.py  # Financial Intent Detection
    │   ├── voice/
    │   │   ├── preprocess.py            # Validation, FFmpeg -> 16kHz mono WAV
    │   │   ├── aasist_detector.py       # AASIST model wrapper & score interpreter
    │   │   └── stt.py                   # Transcription service (ElevenLabs Scribe / fallback)
    │   ├── video/
    │   │   ├── preprocess.py            # OpenCV frame extraction, face detection/tracking
    │   │   ├── landmarks.py             # MediaPipe FaceLandmarker ROI extraction
    │   │   └── deepfake_detector.py     # Research-backed video classifier + aggregation
    │   └── bioshield/
    │       ├── roi_extractor.py         # Forehead, left cheek, right cheek RGB time series
    │       ├── rppg.py                  # POS & CHROM pulse estimation
    │       └── quality.py               # SNR / motion / lighting / FPS quality & uncertainty
    ├── approachguard/
    │   ├── call_service.py              # Fake call recording transcription & context
    │   ├── sms_service.py               # SMS text, URL, payment & impersonation checks
    │   ├── whatsapp_service.py          # Pasted text, OCR screenshot, voice note pipeline
    │   ├── websites/
    │   │   ├── ssrf_fetcher.py          # Private-IP blocking, redirect inspection, safe fetch
    │   │   ├── reputation.py            # Safe Browsing / VirusTotal adapters (optional)
    │   │   └── service.py               # Domain, form, and brand impersonation analyzer
    │   ├── ad_service.py                # Screenshot OCR, claims, fake brands, payment links
    │   ├── qr/
    │   │   ├── decoder.py               # Local OpenCV + zxing-cpp decode (no auto-open)
    │   │   └── service.py               # URI/UPI/URL risk inspection
    │   └── identity/service.py          # Initial brand & identity impersonation helper
    ├── risk_engine/
    │   ├── engine.py                    # Central Risk Engine (explainable rule + weight engine)
    │   ├── incidents.py                 # Incident grouping, chronological timeline, reports
    │   └── recommendations.py           # Safe next-step generator
    └── elevenlabs/
        ├── guardian.py                  # FraudShield Guardian tool dispatcher & guardrails
        └── client.py                    # Signed WebRTC/WebSocket session token helper
```

---

## 3. REST API Surface

### HookGuard Endpoints
- `POST /api/hook/analyze/text` — Full Conversation Intelligence + PressureGuard + Trust Manipulation + Financial Intent + Central Risk update (optional `incident_id` and `approach_context`).
- `POST /api/hook/analyze/audio` — Upload audio -> validate -> preprocess -> AASIST inference + STT transcript -> HookGuard text pipeline -> combined explainable report.
- `POST /api/hook/analyze/video` — Upload video -> validate -> frame/face/landmark extraction -> Video Deepfake Classifier + BioShield rPPG -> aggregated report with quality & uncertainty.
- `POST /api/hook/analyze/pressure` — Dedicated PressureGuard contextual analysis.
- `POST /api/hook/analyze/financial-intent` — Dedicated Financial Intent & credential-request detection.

### ApproachGuard Endpoints
- `POST /api/approach/analyze/call` — Uploaded call recording -> STT + impersonation/request check -> HookGuard forwarding.
- `POST /api/approach/analyze/sms` — SMS text -> URL/payment/impersonation analysis -> HookGuard context.
- `POST /api/approach/analyze/whatsapp` — Pasted text, screenshot (OCR), or voice note -> context extraction -> HookGuard context.
- `POST /api/approach/analyze/website` — URL validation -> SSRF-safe fetch & redirect chain -> form/impersonation/reputation analysis.
- `POST /api/approach/analyze/advertisement` — Ad screenshot -> OCR -> unrealistic return / brand impersonation / payment link detection.
- `POST /api/approach/analyze/qr` — QR image -> local decode -> destination & UPI/URL inspection (never auto-executed).

### Incidents & Shared Endpoints
- `POST /api/incidents` — Create incident.
- `GET /api/incidents` — List user incidents (for Dashboard & History).
- `GET /api/incidents/{incident_id}` — Fetch incident details, timeline, Hook & Approach findings.
- `POST /api/incidents/{incident_id}/analyses` — Attach existing or new analysis to an incident.
- `GET /api/incidents/{incident_id}/report` — Generate structured, explainable combined incident report.
- `DELETE /api/incidents/{incident_id}` — User-controlled deletion of incident & temporary/consented artifacts.

### Conversational Assistant
- `POST /api/assistant/analyze` — Backend tool endpoint called by **FraudShield Guardian** (ElevenLabs) to run or retrieve real backend analyses and return grounded findings + safe actions.
- `GET /api/assistant/session` — Issues short-lived ElevenLabs conversational agent signed URL without exposing `ELEVENLABS_API_KEY` to the browser.

---

## 4. Central Risk Engine Design

Every module returns standardized `Finding` objects:
- `module_name`: e.g. `pressure_guard`, `aasist_voice`, `bioshield_rppg`, `approach_qr`
- `category`: `synthetic_media` | `scam_intent` | `approach_vector`
- `description`: Human-readable evidence-backed explanation
- `evidence`: Extracted text spans, timestamps, frame ranges, URLs, or decoded QR payloads
- `model_output`: Raw/uncalibrated score or label (never misrepresented as calibrated probability)
- `confidence` / `uncertainty`: Explicit qualitative/numeric uncertainty
- `signal_quality`: `sufficient` | `degraded` | `insufficient` | `unavailable`
- `recommended_action`: Concrete verification or protective step

### Score Separation & Aggregation
- **`hook_risk` (0–100):** Derived from HookGuard modules (scam-intent signals weighted by context severity + synthetic-media indicators when signal quality is sufficient; never averaged blindly across missing modules).
- **`approach_risk` (0–100):** Derived from ApproachGuard entry-point findings when present (`null` if no ApproachGuard evidence exists).
- **`overall_risk` (0–100):** Driven primarily by `hook_risk`, boosted (with documented rationale) when `approach_risk` corroborates the same incident.
- **Prototype Risk Bands:** `0–29` Low | `30–59` Moderate | `60–79` High | `80–100` Critical *(explicitly labeled as illustrative prototype bands, not calibrated fraud probabilities; absence of warnings is never reported as proof of safety).*

---

## 5. Database Schema (Supabase PostgreSQL + RLS)

Tables (all protected with `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` scoped by `auth.uid() = user_id`):
1. `users` — `id (uuid PK -> auth.users)`, `email`, `display_name`, `preferred_language`, `created_at`
2. `incidents` — `id`, `user_id`, `title`, `status`, `overall_risk`, `hook_risk`, `approach_risk`, `created_at`
3. `analyses` — `id`, `incident_id (nullable FK)`, `user_id`, `cycle_type (hook|approach)`, `module_name`, `input_type`, `analysis_status (completed|inconclusive|unavailable|failed)`, `risk_score`, `explanation`, `raw_metadata (jsonb)`, `created_at`
4. `analysis_signals` — `id`, `analysis_id (FK cascade)`, `signal_name`, `evidence`, `score`, `confidence`, `quality_status`
5. `trusted_contacts` — `id`, `user_id`, `contact_name`, `verification_method`, `consent_status`, `created_at`
6. `security_events` — `id`, `incident_id (FK)`, `user_id`, `event_type`, `description`, `timestamp`

**Media Retention Policy:** Uploaded audio/video/images are processed in ephemeral temp storage and deleted immediately after analysis unless the user explicitly opts in (`retain_media_consent = true`), in which case files are stored in a private Supabase Storage bucket accessed via short-lived signed URLs.

---

## 6. Frontend Information Architecture (`frontend/`)

- **Stack:** React + Vite + Tailwind CSS + TypeScript.
- **Visual Direction:** Dark navy canvas (`#070B14` / `#0B1221`), electric blue & violet/purple accents, crisp typography, evidence-first cards, explicit empty states (`"No analyses yet"`) until real backend records exist.
- **Primary Navigation Order:**
  1. Dashboard *(HookGuard hero entry point + recent real incidents)*
  2. HookGuard *(Sub-pages: Overview, Voice Deepfake Detection, Video Deepfake Detection, BioShield, PressureGuard, Trust and Financial Intent)*
  3. ApproachGuard *(Supporting section — Sub-pages: Calls, SMS, WhatsApp, Websites, Advertisements, QR codes)*
  4. Incident Analysis *(Timeline, Hook findings, Approach findings, Combined risk, Evidence, Recommended actions)*
  5. FraudShield Guardian *(ElevenLabs live voice/text interface grounded in backend tools)*
  6. Security History
  7. Trusted Circle
  8. Emergency Response
  9. Settings *(Consent controls, retention preferences, data deletion)*
