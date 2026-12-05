# FraudShield AI

**Hook-first AI scam, social-engineering, and deepfake detection platform.**

- **HookGuard (Primary):** Conversation Intelligence, PressureGuard, Trust Manipulation, Financial Intent, AASIST Voice Deepfake Detection, Video Deepfake Classification, and BioShield rPPG (`POS` / `CHROM`).
- **ApproachGuard (Supporting):** Fake Call, SMS, WhatsApp (text/OCR/voice), SSRF-safe Website Inspection, Advertisement OCR, and Local QR Code Inspection.
- **Central Risk Engine & Incident Manager:** Separate `hook_risk`, `approach_risk`, and `overall_risk` with chronological timelines and explainable reports.
- **FraudShield Guardian:** ElevenLabs-ready conversational layer strictly grounded in verified backend results.

---

## Quick Start (Local Development)

### 1. Environment Configuration
1. Copy `.env.example` to `.env` (and create `frontend/.env` with `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`).
2. Run [`backend/database/migrations/001_initial_schema.sql`](backend/database/migrations/001_initial_schema.sql) in your Supabase SQL Editor.

### 2. Backend (FastAPI)
```powershell
cd d:\scamlence
backend\.venv\Scripts\uvicorn backend.main:app --reload --port 8000
```
Cloud deployments use [`backend/requirements.txt`](backend/requirements.txt) (compact CPU PyTorch + `backend/Dockerfile` + `render.yaml`). For local NVIDIA GPU acceleration, install [`backend/requirements-cuda.txt`](backend/requirements-cuda.txt).

### 3. Frontend (React + Vite + Tailwind + TypeScript)
```powershell
cd d:\scamlence\frontend
npm run dev
```

### 4. Tests
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

---

## Documentation & Limitations
See `documentation/` for full architecture, API key setup, model notes, and risk-band disclaimers. Prototype risk bands (`0–29`, `30–59`, `60–79`, `80–100`) and raw model scores are illustrative indicators, not calibrated fraud probabilities.
