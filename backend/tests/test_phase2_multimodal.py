import io
import math
import struct
import tempfile
import wave
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.core.security import AuthenticatedUser, get_current_user
from backend.main import app
from backend.schemas.common import AnalysisStatus, SignalQuality
from backend.services.hookguard.bioshield.rppg import analyze_bioshield_rppg
from backend.services.hookguard.video.deepfake_detector import video_deepfake_detector
from backend.services.hookguard.video.preprocess import ExtractedVideoData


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


def _make_wav_bytes(duration_sec: float = 4.2, sample_rate: int = 16000, freq_hz: float = 220.0) -> bytes:
    buf = io.BytesIO()
    n_samples = int(duration_sec * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            val = int(12000 * math.sin(2.0 * math.pi * freq_hz * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def test_audio_invalid_extension_rejected(authed_client: TestClient):
    resp = authed_client.post(
        "/api/hook/analyze/audio",
        files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_audio_aasist_end_to_end(authed_client: TestClient):
    wav_bytes = _make_wav_bytes(duration_sec=4.2)
    resp = authed_client.post(
        "/api/hook/analyze/audio",
        files={"file": ("sample_voice.wav", wav_bytes, "audio/wav")},
        data={"relationship_claimed": "Family Member"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["audio_quality"]["duration_seconds"] >= 4.0
    vd = body["voice_deepfake"]
    assert vd["windows_evaluated"] >= 1
    assert vd["raw_spoof_logit"] is not None
    assert vd["raw_bonafide_logit"] is not None
    assert vd["uncalibrated_spoof_score"] is not None
    assert "uncalibrated" in vd["calibration_warning"].lower()
    assert body["transcription"]["status"] in {"completed", "inconclusive", "unavailable"}


def test_bioshield_rppg_recovers_synthetic_pulse_and_flags_insufficient():
    fps = 30.0
    n_frames = 240  # 8 seconds
    t = np.arange(n_frames) / fps
    # 1.2 Hz cardiac wave = 72 BPM
    pulse = 2.0 * np.sin(2.0 * np.pi * 1.2 * t)
    # Realistic skin baseline RGB + subtle green-dominant pulse modulation (like real hemoglobin)
    base_rgb = np.column_stack([
        180.0 + 0.3 * pulse,
        140.0 + 1.0 * pulse,
        115.0 + 0.2 * pulse,
    ])
    video_data = ExtractedVideoData(
        fps=fps,
        total_frames=n_frames,
        duration_seconds=8.0,
        roi_rgb_series={
            "forehead": [row for row in base_rgb],
            "left_cheek": [row for row in base_rgb],
            "right_cheek": [row for row in base_rgb],
        },
        tracked_face_frames=n_frames,
        total_rppg_frames=n_frames,
        brightness_values=[145.0] * n_frames,
    )
    res = analyze_bioshield_rppg(video_data)
    assert res.status == AnalysisStatus.COMPLETED
    assert res.signal_quality == SignalQuality.SUFFICIENT
    assert res.pos_result is not None and res.pos_result.estimated_bpm is not None
    assert 65.0 <= res.pos_result.estimated_bpm <= 79.0
    assert res.chrom_result is not None and res.chrom_result.estimated_bpm is not None
    assert 65.0 <= res.chrom_result.estimated_bpm <= 79.0

    # Short / low-FPS video must return inconclusive, never fabricated BPM
    short_data = ExtractedVideoData(
        fps=10.0,
        total_frames=20,
        duration_seconds=2.0,
        tracked_face_frames=20,
        total_rppg_frames=20,
    )
    short_res = analyze_bioshield_rppg(short_data)
    assert short_res.status == AnalysisStatus.INCONCLUSIVE
    assert short_res.signal_quality == SignalQuality.INSUFFICIENT
    assert short_res.pos_result is None


def test_video_endpoint_handles_valid_mp4(authed_client: TestClient):
    with tempfile.TemporaryDirectory() as tmp:
        mp4_path = Path(tmp) / "test.mp4"
        writer = cv2.VideoWriter(str(mp4_path), cv2.VideoWriter_fourcc(*"mp4v"), 24.0, (160, 120))
        for _ in range(30):
            frame = np.full((120, 160, 3), 120, dtype=np.uint8)
            writer.write(frame)
        writer.release()
        mp4_bytes = mp4_path.read_bytes()

    resp = authed_client.post(
        "/api/hook/analyze/video",
        files={"file": ("test.mp4", mp4_bytes, "video/mp4")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["video_deepfake"]["status"] in {"completed", "inconclusive", "unavailable"}
    assert body["bioshield_rppg"]["status"] == "inconclusive"
    assert body["bioshield_rppg"]["signal_quality"] == "insufficient"

    live_resp = authed_client.post(
        "/api/hook/analyze/bioshield-live",
        files={"file": ("live_chunk.mp4", mp4_bytes, "video/mp4")},
    )
    assert live_resp.status_code == 200
    live_body = live_resp.json()
    assert live_body["status"] == "inconclusive"
    assert live_body["signal_quality"] == "insufficient"


def test_video_deepfake_classifier_loads_and_infers():
    assert video_deepfake_detector._ensure_loaded() is True
    face_crop = np.full((224, 224, 3), 135, dtype=np.uint8)
    vd = ExtractedVideoData(
        fps=25.0,
        total_frames=30,
        duration_seconds=1.2,
        classifier_frames=[(0, 0.0, face_crop), (15, 0.6, face_crop)],
        tracked_face_frames=30,
        total_rppg_frames=30,
    )
    res = video_deepfake_detector.infer(vd)
    assert res.status in {AnalysisStatus.COMPLETED, AnalysisStatus.INCONCLUSIVE}
    assert res.frames_evaluated == 2
    assert res.mean_fake_score is not None
    assert 0.0 <= res.mean_fake_score <= 1.0
