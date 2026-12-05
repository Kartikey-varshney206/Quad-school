from pathlib import Path
from typing import List
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and root .env."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    backend_cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 25
    rate_limit_per_minute: int = 30

    # Supabase
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "fraudshield-evidence"

    @field_validator("supabase_url", mode="before")
    @classmethod
    def _normalize_supabase_url(cls, val: str) -> str:
        raw = str(val or "").strip()
        if not raw:
            return ""
        parsed = urlparse(raw)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
        return raw.rstrip("/")

    # NVIDIA NIM (OpenAI-compatible LLM & optional AI Vision OCR)
    nvidia_api_key: str = ""
    nvidia_llm_model: str = "meta/llama-3.1-70b-instruct"
    nvidia_ocr_model: str = ""
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"

    # ElevenLabs
    elevenlabs_api_key: str = ""
    elevenlabs_agent_id: str = ""
    elevenlabs_phone_number_id: str = ""
    default_registered_phone: str = ""
    elevenlabs_widget_url: str = ""
    elevenlabs_share_url: str = ""

    # Optional URL Threat Reputation
    google_safe_browsing_api_key: str = ""
    virustotal_api_key: str = ""

    # Local ML / OCR
    model_device: str = "auto"
    ocr_engine: str = "auto"
    aasist_weights_path: str = "research/audio_deepfake/aasist_repo/models/weights/AASIST.pth"
    video_deepfake_model_id: str = "dima806/deepfake_vs_real_image_detection"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.backend_cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_anon_key.strip())

    @property
    def nvidia_configured(self) -> bool:
        return bool(self.nvidia_api_key.strip() and self.nvidia_llm_model.strip())


settings = Settings()
