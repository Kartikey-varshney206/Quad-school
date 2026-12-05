# FraudShield AI — Models, Compute & Deployment Requirements

---

## 1. Local Hardware & Compute Budget

- **Detected GPU:** NVIDIA GeForce RTX 3050 Laptop GPU (**4 GB VRAM**, CUDA 13.2 driver)
- **Python:** 3.12.6 | **Node.js:** v24.14.0

### VRAM & Execution Strategy
4 GB VRAM is well-suited for sequential or lightweight inference if models are loaded cleanly:
1. **AASIST (Audio Anti-Spoofing):** ~297K parameters (~1–2 MB weights; < 300 MB VRAM during inference). Runs very fast on CUDA or CPU.
2. **Video Deepfake Classifier:** Use a compact vision backbone (e.g., ViT-base / EfficientNet-B0/B2 / ConvNeXt-tiny fine-tuned on FaceForensics++/DFDC faces) running batched inference on sampled face crops (16–32 frames per video) in `torch.no_grad()` + FP16 where supported (~0.5–1.5 GB VRAM).
3. **MediaPipe Face Landmarker & OpenCV:** Run on CPU with minimal memory overhead.
4. **BioShield rPPG (POS / CHROM):** Pure NumPy / SciPy signal processing on CPU.
5. **LLM / NLP & STT:** Offloaded via API to NVIDIA NIM and ElevenLabs Scribe, keeping local VRAM free for audio/video deepfake inference.

---

## 2. Model Downloads & Research Assets

| Component | Source / Reference | Storage Location | Fallback Behavior if Unavailable |
| --- | --- | --- | --- |
| **AASIST** | `https://github.com/clovaai/aasist` (official `AASIST.pth` / `AASIST-L.pth` checkpoint) | `research/audio_deepfake/` | Explicit `analysis_status="unavailable"` with diagnostic reason; never fabricates scores |
| **RawNet2** *(optional)* | `https://github.com/Jungjee/RawNet` | `research/audio_deepfake/` | Optional secondary detector if time/resources permit |
| **Video Deepfake Classifier** | Research-backed FaceForensics++ / DFDC pretrained weights (e.g., HuggingFace `prithivMLmods/Deep-Fake-Detector-v2-Model` or `dima806/deepfake_vs_real_image_detection`, verified at Phase 2 integration) | `research/video_deepfake/` & HF cache | Explicit `analysis_status="unavailable"`; face detection/landmarks alone never claim deepfake detection |
| **MediaPipe Face Mesh / Landmarker** | `mediapipe` Python package + `face_landmarker.task` bundle | `research/video_deepfake/` | Explicit failure/unavailable status |
| **BioShield rPPG** | Reference: `https://github.com/NetherlandsForensicInstitute/rPPG-Deepfake-Detection` (POS & CHROM implementations) | `research/rppg/` & `backend/services/hookguard/bioshield/` | Returns `inconclusive` when SNR, motion, compression, lighting, or FPS is insufficient |

### Dataset Evaluation Plan
- **Audio (AASIST):** Evaluate against sample subsets of **ASVspoof 2019 LA / ASVspoof 2021** (covering clean, noisy, telephony-compressed `alaw`/`ulaw`/codec conditions, diverse speakers, and unseen TTS/VC systems) and document EER / score distribution caveats in `research/audio_deepfake/EVALUATION.md`.
- **Video + rPPG:** Test on consented/synthetic benchmark clips across high-quality vs. compressed/low-light/moving conditions to verify quality thresholds and ensure no false certainty.

---

## 3. Deployment Architecture

| Layer | Target Platform | Notes |
| --- | --- | --- |
| **Frontend** | **Vercel** | Static Vite React build (`frontend/`), `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY` |
| **Backend** | **Render** (Docker Web Service) or GPU-enabled container host | Python 3.12 + `ffmpeg` + `tesseract-ocr` + PyTorch CPU/CUDA image. Note: Render free/standard CPU instances can run AASIST & compact ViT/EfficientNet at reduced throughput; GPU deployment or quantized ONNX/TorchScript export is recommended for production latency. |
| **Database, Auth, Storage** | **Supabase** | Managed PostgreSQL + RLS + Supabase Auth + Private Storage bucket with short-lived signed URLs |

### Important Deployment Limitations to Document
- Browser web apps cannot automatically intercept carrier phone calls, private SMS inboxes, or encrypted WhatsApp databases. All inputs come from user uploads, pasted messages, screenshots, URLs, or explicitly consented browser mic/camera sessions.
- Prototype risk bands (`0–29`, `30–59`, `60–79`, `80–100`) and raw model logits are **not calibrated fraud probabilities**.
