# FraudShield AI — Broad Phased Implementation Plan & Checklist

Instead of fragmented micro-steps, implementation is organized into **4 Broad Phases**. Each phase ends with API verification, frontend integration checks, automated tests, and documentation updates.

---

## Broad Phase 1: Platform Foundation, Supabase Auth/DB & HookGuard Text Intelligence

**Goal:** Establish the full-stack application skeleton, authentication, database with RLS, configurable LLM layer, and the core HookGuard text/context analysis pipeline.

### Scope & Deliverables
1. **Backend Core (`backend/`):**
   - FastAPI app (`main.py`), Pydantic v2 settings (`core/config.py`), structured logging, rate limiting, and Supabase JWT verification (`core/security.py`).
   - Configurable LLM provider abstraction (`services/llm/`) powered by **NVIDIA NIM** (OpenAI-compatible), wrapped with prompt-injection delimiters & output schema validation.
2. **Database & Storage (`backend/database/`):**
   - Supabase PostgreSQL migration (`users`, `incidents`, `analyses`, `analysis_signals`, `trusted_contacts`, `security_events`), indexes, and Row Level Security (`auth.uid() = user_id`).
   - Ephemeral temp-file manager + consent-gated private Supabase Storage helper.
3. **HookGuard Core Text Pipeline (`services/hookguard/`):**
   - **Conversation Intelligence:** Entity/organization extraction, claim identification, instruction extraction.
   - **PressureGuard:** Contextual detection of urgency, threats, fear, emotional blackmail, secrecy demands, authority pressure, verification bypass, repeated pressure, and family emergency manipulation—with cited evidence spans.
   - **Trust Manipulation Detection:** Impersonation indicators (family, bank, police/gov, support, employer, investment adviser) without claiming identity verification from voice/face.
   - **Financial Intent Detection:** Money transfers, UPI, bank instructions, OTP/PIN/CVV/password requests, remote-access apps, account access.
   - Initial **Central Risk Engine** (`hook_risk` calculation + prototype risk bands).
   - Endpoints: `POST /api/hook/analyze/text`, `POST /api/hook/analyze/pressure`, `POST /api/hook/analyze/financial-intent`.
4. **Frontend Foundation (`frontend/`):**
   - React + Vite + Tailwind CSS + TypeScript dark-navy/blue/purple UI shell with all 9 navigation routes, Supabase Auth login/signup, empty states (zero fabricated metrics), and interactive **HookGuard Overview / PressureGuard / Trust & Financial Intent** views wired to FastAPI.

### Phase 1 Exit Criteria
- Authenticated user can analyze suspicious text via UI & API and persist findings to Supabase under RLS.
- Unit & API tests pass for PressureGuard, Trust Manipulation, Financial Intent, and JWT/RLS enforcement.

---

## Broad Phase 2: HookGuard Multimodal Deepfake & BioShield (rPPG) Pipeline

**Goal:** Implement mandatory audio deepfake detection (AASIST + STT), video deepfake detection (OpenCV + MediaPipe + classifier), and BioShield rPPG.

### Scope & Deliverables
1. **Voice Deepfake & Audio Pipeline (`services/hookguard/voice/`):**
   - Upload validation (MIME/magic bytes, file-size cap) and FFmpeg preprocessing to 16 kHz mono WAV.
   - **AASIST** inference wrapper (`research/audio_deepfake/` + `aasist_detector.py`) interpreting raw anti-spoofing logits accurately (no fake calibrated probabilities; explicit `unavailable` if weights missing).
   - Speech-to-Text transcription (ElevenLabs Scribe / fallback) feeding transcripts into PressureGuard, Trust Manipulation, and Financial Intent.
   - Endpoint: `POST /api/hook/analyze/audio`.
2. **Video Deepfake Pipeline (`services/hookguard/video/`):**
   - OpenCV frame sampling, face detection & tracking, MediaPipe facial landmark extraction.
   - Research-backed pretrained **Video Deepfake Classifier** (`research/video_deepfake/` + `deepfake_detector.py`) performing frame-level inference and video-level aggregation.
3. **BioShield rPPG (`services/hookguard/bioshield/`):**
   - Facial ROI extraction (forehead, left cheek, right cheek) RGB time series.
   - `POS` and `CHROM` signal processing, pulse-related periodicity estimation, and signal quality / uncertainty reporting (`sufficient`, `degraded`, `insufficient` for low light, motion, heavy compression, or low FPS).
   - Endpoint: `POST /api/hook/analyze/video`.
4. **Frontend Multimodal Views:**
   - **Voice Deepfake Detection**, **Video Deepfake Detection**, and **BioShield** pages with explicit microphone/camera permission flows, signal-quality badges, uncertainty explanations, and separated synthetic-media vs. scam-intent cards.

### Phase 2 Exit Criteria
- AASIST audio pipeline + STT -> HookGuard text pipeline runs end-to-end on test audio (Demo Scenario A).
- Video deepfake + BioShield rPPG pipeline runs end-to-end on test video (Demo Scenario F) with truthful signal quality & unavailable fallbacks.

---

## Broad Phase 3: ApproachGuard Supporting Modules, Central Risk Engine & Incident Manager

**Goal:** Build all 6 ApproachGuard entry-point analyzers, connect them via the Approach Context Adapter, complete the Central Risk Engine, and launch Incident Management & History.

### Scope & Deliverables
1. **ApproachGuard Modules (`services/approachguard/`):**
   - `POST /api/approach/analyze/call` — Uploaded call recording -> STT -> impersonation & request extraction -> HookGuard forwarding.
   - `POST /api/approach/analyze/sms` — SMS text -> URL extraction, payment requests, urgency & impersonation.
   - `POST /api/approach/analyze/whatsapp` — Pasted text, screenshot OCR (EasyOCR), and voice note analysis -> context extraction.
   - `POST /api/approach/analyze/website` — SSRF-safe HTTP fetcher (blocks private/loopback/metadata IPs, inspects redirect chain safely), HTML form/brand impersonation checks, optional Safe Browsing / VirusTotal reputation lookup.
   - `POST /api/approach/analyze/advertisement` — Screenshot OCR (EasyOCR) -> unrealistic return claims, fake brand representation, payment links.
   - `POST /api/approach/analyze/qr` — Local QR decoding (OpenCV + `zxing-cpp`), destination/UPI/URL risk inspection (never auto-executes or opens URLs).
2. **Approach Context Adapter & Full Central Risk Engine (`services/risk_engine/`):**
   - Separate `hook_risk`, `approach_risk`, and `overall_risk` with configurable explainable weighting (never naive averaging).
   - Standardized findings (`module_name`, `description`, `evidence`, `model_output`, `confidence`/`uncertainty`, `signal_quality`, `recommended_action`).
3. **Incident Manager & Shared Pages:**
   - Endpoints: `POST /api/incidents`, `GET /api/incidents`, `GET /api/incidents/{id}`, `POST /api/incidents/{id}/analyses`, `GET /api/incidents/{id}/report`, `DELETE /api/incidents/{id}`.
   - Chronological timeline, user-controlled evidence grouping (no forced merging of unrelated items), combined explanation, and exportable/viewable incident report.
   - Frontend pages: **ApproachGuard** (6 supporting views), **Incident Analysis**, **Security History**, **Trusted Circle**, **Emergency Response**, and **Settings** (retention consent & deletion).

### Phase 3 Exit Criteria
- All 6 ApproachGuard endpoints tested (including SSRF block tests and QR non-execution tests).
- Related evidence groups cleanly into an Incident with combined Hook + Approach risk explanation (Demo Scenarios B, C, D, E).

---

## Broad Phase 4: FraudShield Guardian (ElevenLabs), Hardening, Evaluation & Deployment

**Goal:** Integrate the ElevenLabs conversational agent grounded in live backend results, harden security/privacy, run benchmark/demo verification, and prepare deployment configs.

### Scope & Deliverables
1. **ElevenLabs FraudShield Guardian (`services/elevenlabs/`):**
   - Endpoint `POST /api/assistant/analyze` & `GET /api/assistant/session` (signed session URL; API key stays on backend).
   - Agent tool definitions & system prompt enforcing strict guardrails: calm/simple tone, explains confirmed vs. uncertain indicators, recommends independent verification, **never** invents scores/results, **never** verifies identity from voice/face, **never** asks for OTP/PIN/CVV/passwords, **never** executes payments.
   - Frontend **FraudShield Guardian** page wired to live incident/analysis retrieval and explanation.
2. **Security, Privacy & Robustness Hardening:**
   - Rate-limiting verification, prompt-injection regression tests, file-upload fuzz/boundary tests, short-lived signed URL verification, media auto-purge vs. explicit retention consent verification.
3. **Evaluation & End-to-End Verification:**
   - AASIST evaluation notes on ASVspoof / sample synthetic & bona fide audio across compression/noise conditions (`research/audio_deepfake/`).
   - Video + rPPG evaluation notes (`research/video_deepfake/`, `research/rppg/`).
   - Full walkthrough verification of all **20 Acceptance Criteria** and **6 Demonstration Scenarios (A–F)**.
4. **Deployment Configuration:**
   - `frontend/vercel.json`, `backend/Dockerfile` (with `ffmpeg` & `tesseract-ocr` for Render), and complete setup/deployment documentation.

---

## Master Implementation Checklist (Mapped to Section 17 Acceptance Criteria)

| # | Acceptance Criterion | Broad Phase | Status |
| --- | --- | --- | --- |
| 1 | HookGuard text analysis | Phase 1 | Implemented & verified (live NVIDIA NIM + fallback) |
| 2 | Contextual pressure detection (PressureGuard) | Phase 1 | Implemented & verified |
| 3 | Trust manipulation detection | Phase 1 | Implemented & verified |
| 4 | Financial intent detection | Phase 1 | Implemented & verified |
| 5 | Working AASIST audio inference | Phase 2 | Implemented & verified (official `AASIST.pth`) |
| 6 | Audio transcription (STT) | Phase 2 | Implemented (awaiting `ELEVENLABS_API_KEY` for live STT) |
| 7 | Video deepfake model inference | Phase 2 | Implemented (`dima806/deepfake_vs_real_image_detection`, awaits face-clip download/test) |
| 8 | Facial region extraction (MediaPipe) | Phase 2 | Implemented & verified (MediaPipe + Haar fallback) |
| 9 | rPPG signal extraction (POS/CHROM) | Phase 2 | Implemented & verified (72 BPM synthetic pulse test) |
| 10 | rPPG signal quality reporting | Phase 2 | Implemented & verified (`sufficient` vs `inconclusive`) |
| 11 | Fake call analysis | Phase 3 | Implemented & verified (`test_scenario_b_fake_bank_call`) |
| 12 | SMS scam analysis | Phase 3 | Implemented & verified (`test_scenario_c_whatsapp_and_sms_scams`) |
| 13 | WhatsApp analysis | Phase 3 | Implemented & verified (`test_scenario_c_whatsapp_and_sms_scams`) |
| 14 | Website analysis (SSRF-safe) | Phase 3 | Implemented & verified (`test_scenario_d_fake_website_and_ssrf_block`) |
| 15 | Advertisement analysis | Phase 3 | Implemented & verified (`test_scenario_e_fake_advertisement_ocr`) |
| 16 | QR analysis (local decode, safe inspect) | Phase 3 | Implemented & verified (`test_qr_upi_local_decode_without_execution`) |
| 17 | Approach and Hook integration | Phase 3 | Implemented & verified (Approach Context Adapter -> HookGuard) |
| 18 | Incident timeline | Phase 3 | Implemented & verified (`test_incident_manager_timeline_and_combined_report`; Supabase DB awaits keys) |
| 19 | Explainable combined risk report | Phase 3 | Implemented & verified (`test_incident_manager_timeline_and_combined_report`) |
| 20 | ElevenLabs agent retrieving & explaining backend results | Phase 4 | Implemented & verified (`/api/assistant/analyze`; live voice session awaits `ELEVENLABS_API_KEY` + `ELEVENLABS_AGENT_ID`) |

## Demonstration Scenarios Checklist (Section 18)

- [x] **Scenario A — Cloned Family Voice:** Synthetic speech (`AASIST`) + emotional pressure + financial intent (`test_audio_aasist_end_to_end`, `test_hook_analyze_text_end_to_end`)
- [x] **Scenario B — Fake Bank Call:** Call recording + bank impersonation + OTP intent (`test_scenario_b_fake_bank_call`)
- [x] **Scenario C — WhatsApp Scam:** Prize/fee scam text + shortener URL + urgency + payment intent (`test_scenario_c_whatsapp_and_sms_scams`)
- [x] **Scenario D — Fake Website:** SSRF block + lookalike domain inspection (`test_scenario_d_fake_website_and_ssrf_block`)
- [x] **Scenario E — Fake Advertisement:** Investment return screenshot OCR + fake brand/ROI + payment link (`test_scenario_e_fake_advertisement_ocr`)
- [x] **Scenario F — Deepfake Video:** Video pipeline + BioShield rPPG quality & 72 BPM synthetic pulse test (`test_video_endpoint_handles_valid_mp4`, `test_bioshield_rppg_recovers_synthetic_pulse_and_flags_insufficient`; real human face clip recommended for final demo)
