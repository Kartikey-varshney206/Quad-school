import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Tuple

import numpy as np
import soundfile as sf

from backend.core.config import settings
from backend.schemas.common import SignalQuality
from backend.schemas.multimodal import AudioQualityMetrics

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".ogg", ".opus", ".m4a", ".flac", ".webm", ".aac"}
TARGET_SAMPLE_RATE = 16000


def find_ffmpeg_executable() -> str | None:
    """Locate ffmpeg on PATH or in standard WinGet Gyan.FFmpeg install directory."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        winget_dir = Path(local_app) / "Microsoft" / "WinGet" / "Packages"
        if winget_dir.exists():
            matches = list(winget_dir.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"))
            if matches:
                return str(matches[0])
    return None


def validate_audio_filename(filename: str) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError(
            f"Unsupported audio format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}."
        )
    return ext


def preprocess_audio_bytes(raw_bytes: bytes, filename: str) -> Tuple[np.ndarray, AudioQualityMetrics, str]:
    """Validate audio bytes, convert to 16 kHz mono WAV via FFmpeg, and compute quality metrics.

    Returns (waveform_float32, AudioQualityMetrics, wav_path_for_stt).
    Caller MUST delete the returned wav_path (and its parent temp dir) in a finally block.
    """
    if not raw_bytes:
        raise ValueError("Uploaded audio file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(f"Audio file exceeds maximum size limit of {settings.max_upload_mb} MB.")

    ext = validate_audio_filename(filename)
    tmp_dir = tempfile.mkdtemp(prefix="fs_audio_")
    in_path = Path(tmp_dir) / f"input{ext}"
    wav_path = Path(tmp_dir) / "normalized_16k.wav"
    in_path.write_bytes(raw_bytes)

    ffmpeg_bin = find_ffmpeg_executable()
    if ext == ".wav":
        # Still normalize sample rate & channels through ffmpeg when available, else soundfile fallback
        if ffmpeg_bin:
            _run_ffmpeg_to_wav(ffmpeg_bin, in_path, wav_path)
        else:
            data, sr = sf.read(str(in_path), dtype="float32", always_2d=False)
            if data.ndim > 1:
                data = np.mean(data, axis=1)
            if sr != TARGET_SAMPLE_RATE:
                raise ValueError(
                    f"FFmpeg is required to resample {sr} Hz WAV audio to {TARGET_SAMPLE_RATE} Hz."
                )
            sf.write(str(wav_path), data, TARGET_SAMPLE_RATE, subtype="PCM_16")
    else:
        if not ffmpeg_bin:
            raise RuntimeError("FFmpeg executable not found on system; cannot decode compressed audio.")
        _run_ffmpeg_to_wav(ffmpeg_bin, in_path, wav_path)

    waveform, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
    if waveform.ndim > 1:
        waveform = np.mean(waveform, axis=1)

    duration = float(len(waveform) / sr) if sr else 0.0
    rms = float(np.sqrt(np.mean(np.square(waveform)))) if len(waveform) else 0.0
    clipping = float(np.mean(np.abs(waveform) >= 0.99)) if len(waveform) else 0.0

    notes = []
    quality = SignalQuality.SUFFICIENT
    if duration < 1.0:
        quality = SignalQuality.INSUFFICIENT
        notes.append(f"Audio is very short ({duration:.2f}s); reliability is limited.")
    elif duration < 2.5:
        quality = SignalQuality.DEGRADED
        notes.append(f"Audio is under 2.5s ({duration:.2f}s); shorter than optimal 4s AASIST window.")
    if rms < 0.003:
        quality = SignalQuality.INSUFFICIENT
        notes.append("Audio signal energy is near silence.")
    if clipping > 0.02:
        if quality == SignalQuality.SUFFICIENT:
            quality = SignalQuality.DEGRADED
        notes.append(f"Clipping detected in {clipping * 100:.1f}% of samples.")

    metrics = AudioQualityMetrics(
        duration_seconds=round(duration, 2),
        sample_rate_hz=int(sr),
        rms_level=round(rms, 5),
        clipping_ratio=round(clipping, 5),
        signal_quality=quality,
        quality_notes=notes,
    )
    return waveform.astype(np.float32), metrics, str(wav_path)


def _run_ffmpeg_to_wav(ffmpeg_bin: str, in_path: Path, out_path: Path) -> None:
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(in_path),
        "-ac",
        "1",
        "-ar",
        str(TARGET_SAMPLE_RATE),
        "-sample_fmt",
        "s16",
        str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    if proc.returncode != 0 or not out_path.exists():
        raise RuntimeError(f"FFmpeg audio conversion failed: {proc.stderr[-300:]}")
