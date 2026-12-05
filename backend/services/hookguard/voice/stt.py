from pathlib import Path

import httpx

from backend.core.config import settings
from backend.core.logging import logger
from backend.schemas.common import AnalysisStatus
from backend.schemas.multimodal import TranscriptionResult


async def transcribe_audio_file(wav_path: str) -> TranscriptionResult:
    """Transcribe normalized WAV audio via ElevenLabs Scribe STT API."""
    api_key = settings.elevenlabs_api_key.strip()
    if not api_key:
        return TranscriptionResult(
            status=AnalysisStatus.UNAVAILABLE,
            notes="ELEVENLABS_API_KEY is not configured; speech-to-text transcription unavailable.",
        )

    audio_file = Path(wav_path)
    if not audio_file.exists():
        return TranscriptionResult(
            status=AnalysisStatus.FAILED,
            notes="Preprocessed audio file missing for transcription.",
        )

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            with open(audio_file, "rb") as fh:
                resp = await client.post(
                    "https://api.elevenlabs.io/v1/speech-to-text",
                    headers={"xi-api-key": api_key},
                    data={"model_id": "scribe_v1"},
                    files={"file": ("audio.wav", fh, "audio/wav")},
                )
        if resp.status_code != 200:
            logger.warning("ElevenLabs STT error %s: %s", resp.status_code, resp.text[:250])
            return TranscriptionResult(
                status=AnalysisStatus.UNAVAILABLE,
                notes=f"ElevenLabs STT returned HTTP {resp.status_code}.",
            )
        body = resp.json()
        transcript = (body.get("text") or "").strip()
        return TranscriptionResult(
            status=AnalysisStatus.COMPLETED if transcript else AnalysisStatus.INCONCLUSIVE,
            transcript=transcript or None,
            language=body.get("language_code"),
            notes="Transcribed via ElevenLabs Scribe." if transcript else "No speech transcript returned.",
        )
    except Exception as exc:
        logger.warning("ElevenLabs STT exception: %s", exc)
        return TranscriptionResult(
            status=AnalysisStatus.UNAVAILABLE,
            notes=f"ElevenLabs STT request failed: {exc}",
        )
