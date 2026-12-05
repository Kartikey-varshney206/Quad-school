# FraudShield AI — API Keys, Services & Environment Setup Guide

All secret API keys stay strictly on the **FastAPI backend** (`d:\scamlence\.env`). Only the public Supabase URL and anon key are used on the frontend (`VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`).

---

## 1. Required Services & `.env` Fields

### A. Supabase (Database, Auth, Storage) — **Required in Phase 1**
From your Supabase Project Dashboard -> **Project Settings -> API**:

| Variable | Scope | Where to find it | Purpose |
| --- | --- | --- | --- |
| `SUPABASE_URL` | Backend + Frontend | Settings -> API -> Project URL | API, Auth & RLS endpoint |
| `SUPABASE_ANON_KEY` | Backend + Frontend | Settings -> API -> `anon` `public` key | Client & user-JWT-scoped database access via RLS |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend *(Optional)* | Settings -> API -> `service_role` secret | Only needed if you later want server-side admin operations or private Storage signed URLs |

**Supabase Setup Steps:**
1. Create a project at [supabase.com](https://supabase.com).
2. Under **Authentication -> Providers**, ensure **Email** is enabled.
3. Under **Storage**, create a **private** bucket named `fraudshield-evidence` (for optional consent-based media retention).
4. Once Phase 1 generates `backend/database/migrations/001_initial_schema.sql`, paste and run it in the Supabase **SQL Editor**.

---

### B. NVIDIA NIM (`build.nvidia.com`) — **Required in Phase 1**
From [build.nvidia.com](https://build.nvidia.com) -> **Get API Key**:

| Variable | Example | Purpose |
| --- | --- | --- |
| `NVIDIA_API_KEY` | `nvapi-...` | Powers PressureGuard, Trust Manipulation, Financial Intent, Conversation Intelligence & Incident explanations |
| `NVIDIA_LLM_MODEL` | `meta/llama-3.1-70b-instruct` | Configurable NVIDIA NIM model name (e.g., `meta/llama-3.1-70b-instruct`, `nvidia/llama-3.1-nemotron-70b-instruct`, `meta/llama-3.3-70b-instruct`) |

*(The OpenAI-compatible base URL `https://integrate.api.nvidia.com/v1` is configured as the default in backend settings.)*

---

### C. ElevenLabs (STT, TTS & FraudShield Guardian) — **Required in Phase 2 & 4**
From [elevenlabs.io](https://elevenlabs.io) -> **Profile -> API Keys**:

| Variable | Purpose |
| --- | --- |
| `ELEVENLABS_API_KEY` | Speech-to-Text (`Scribe`) for audio/call/voice-note transcription, TTS, and Agent session tokens |
| `ELEVENLABS_AGENT_ID` | ID of the **FraudShield Guardian** agent created in ElevenLabs **Conversational AI -> Agents** (needed in Phase 4) |

---

### D. QR Code Scanner & URL Threat Checking — **Step-by-Step Setup**

1. **QR Code Decoding Needs NO API Key:**
   - FraudShield AI decodes QR images **100% locally and safely** in Python using `opencv-python` (`QRCodeDetector`) + `zxing-cpp`.
   - It extracts the raw URL or UPI payment string without ever opening or executing it.
2. **Optional Live URL Threat Reputation (Recommended for QR Links, SMS, WhatsApp & Websites):**
   To check whether a decoded QR URL or suspicious link is flagged for phishing/malware, set up either (or both) free API keys below:

   **Option 1 — Google Safe Browsing API (Free, fast phishing/malware check):**
   1. Go to [console.cloud.google.com](https://console.cloud.google.com/) and sign in.
   2. Click **Select a project -> New Project**, name it `FraudShield-AI`, and click **Create**.
   3. Open **APIs & Services -> Library**, search for **Safe Browsing API**, select it, and click **Enable**.
   4. Go to **APIs & Services -> Credentials -> + Create Credentials -> API key**.
   5. Copy the generated key into `.env` as `GOOGLE_SAFE_BROWSING_API_KEY=...`.

   **Option 2 — VirusTotal API (Free tier, multi-engine domain/URL scan):**
   1. Create a free account at [virustotal.com](https://www.virustotal.com/).
   2. Click your profile avatar (top right) -> **API Key**.
   3. Copy the key into `.env` as `VIRUSTOTAL_API_KEY=...`.

*(If you leave both blank, QR decoding and local URL/UPI/SSRF-safe HTML inspection still work fully; external threat-feed reputation simply reports `unavailable`.)*

---

## 2. Local Windows System Tools

- **FFmpeg (`Gyan.FFmpeg`)**: Installed; converts `.mp3`, `.ogg`, `.opus` (WhatsApp voice notes), `.m4a`, and `.mp4` into 16 kHz mono WAV for AASIST & STT.
- **EasyOCR (Python library)**: Used instead of Tesseract OCR for reading text out of WhatsApp and Advertisement screenshots—pure Python + PyTorch with no external Windows binary installation required.
