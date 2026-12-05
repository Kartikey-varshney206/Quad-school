import json
import re
from typing import Any, Dict

from openai import AsyncOpenAI

from backend.core.config import settings
from backend.core.logging import logger
from backend.services.llm.base import LLMProvider, LLMUnavailableError
from backend.services.llm.prompt_guard import PROMPT_INJECTION_SYSTEM_ADDENDUM


def _extract_json_object(raw: str) -> Dict[str, Any]:
    text = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


class NvidiaNIMProvider(LLMProvider):
    """NVIDIA NIM OpenAI-compatible LLM provider."""

    def __init__(self) -> None:
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if not settings.nvidia_configured:
            raise LLMUnavailableError("NVIDIA_API_KEY or NVIDIA_LLM_MODEL is not configured.")
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=settings.nvidia_api_key,
                base_url=settings.nvidia_base_url,
                timeout=30.0,
            )
        return self._client

    async def analyze_json(self, system_prompt: str, user_payload: str) -> Dict[str, Any]:
        client = self._get_client()
        full_system = f"{system_prompt}\n\n{PROMPT_INJECTION_SYSTEM_ADDENDUM}"
        try:
            response = await client.chat.completions.create(
                model=settings.nvidia_llm_model,
                messages=[
                    {"role": "system", "content": full_system},
                    {"role": "user", "content": user_payload},
                ],
                temperature=0.1,
                max_tokens=4096,
            )
            msg = response.choices[0].message
            content = msg.content or ""
            if not content.strip():
                extra = getattr(msg, "model_extra", None) or {}
                content = str(extra.get("reasoning_content") or "")
            return _extract_json_object(content)
        except LLMUnavailableError:
            raise
        except Exception as exc:
            logger.warning("NVIDIA NIM inference error: %s", exc)
            raise LLMUnavailableError(f"NVIDIA NIM request failed: {exc}") from exc


nvidia_provider = NvidiaNIMProvider()
