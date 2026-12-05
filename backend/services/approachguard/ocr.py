import base64
import io
from typing import Optional

import numpy as np
from openai import AsyncOpenAI
from PIL import Image

from backend.core.config import settings
from backend.core.logging import logger
from backend.schemas.approachguard import OCRResult
from backend.schemas.common import AnalysisStatus

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
_EASYOCR_READER = None


def _validate_image_bytes(raw_bytes: bytes) -> Image.Image:
    if not raw_bytes:
        raise ValueError("Uploaded image is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(f"Image exceeds maximum upload limit of {settings.max_upload_mb} MB.")
    img = Image.open(io.BytesIO(raw_bytes))
    img.verify()
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    return img


def _resolve_nvidia_ocr_model() -> Optional[str]:
    if not settings.nvidia_api_key.strip():
        return None
    if settings.nvidia_ocr_model.strip():
        return settings.nvidia_ocr_model.strip()
    llm_model = settings.nvidia_llm_model.strip()
    if any(tag in llm_model.lower() for tag in ("-vl", "vision", "neva", "paddleocr")):
        return llm_model
    return None


async def _ocr_with_nvidia_vision(raw_bytes: bytes, model_name: str) -> str:
    b64 = base64.b64encode(raw_bytes).decode("ascii")
    client = AsyncOpenAI(
        api_key=settings.nvidia_api_key,
        base_url=settings.nvidia_base_url,
        timeout=35.0,
    )
    resp = await client.chat.completions.create(
        model=model_name,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Extract ALL visible text, URLs, phone numbers, UPI IDs, brand names, "
                            "and claims from this screenshot verbatim. Return plain extracted text only."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    },
                ],
            }
        ],
        temperature=0.0,
        max_tokens=1500,
    )
    msg = resp.choices[0].message
    content = (msg.content or "").strip()
    if not content:
        extra = getattr(msg, "model_extra", None) or {}
        content = str(extra.get("reasoning_content") or "").strip()
    return content


def _ocr_with_easyocr(img: Image.Image) -> str:
    global _EASYOCR_READER
    import easyocr  # noqa: WPS433
    import torch  # noqa: WPS433

    if _EASYOCR_READER is None:
        pref = settings.model_device.lower()
        use_gpu = (pref == "cuda" or pref == "auto") and torch.cuda.is_available()
        _EASYOCR_READER = easyocr.Reader(["en"], gpu=use_gpu, verbose=False)
    arr = np.array(img)
    lines = _EASYOCR_READER.readtext(arr, detail=0, paragraph=True)
    return "\n".join(str(line).strip() for line in lines if str(line).strip())


async def extract_text_from_image_bytes(raw_bytes: bytes) -> OCRResult:
    """Extract text from screenshot using configured OCR engine (AI Vision first when auto, EasyOCR fallback)."""
    img = _validate_image_bytes(raw_bytes)
    mode = settings.ocr_engine.lower().strip()
    vision_model = _resolve_nvidia_ocr_model()

    if mode in {"auto", "ai_vision"} and vision_model:
        try:
            # Re-encode normalized PNG to ensure safe clean format for API
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            text = await _ocr_with_nvidia_vision(buf.getvalue(), vision_model)
            if text:
                return OCRResult(
                    status=AnalysisStatus.COMPLETED,
                    engine_used=f"nvidia_vision:{vision_model}",
                    extracted_text=text,
                    notes="Text extracted using NVIDIA AI Vision model.",
                )
        except Exception as exc:
            logger.warning("NVIDIA AI Vision OCR failed (%s); checking EasyOCR fallback.", exc)
            if mode == "ai_vision":
                return OCRResult(
                    status=AnalysisStatus.UNAVAILABLE,
                    engine_used=f"nvidia_vision:{vision_model}",
                    notes=f"NVIDIA AI Vision OCR failed: {exc}",
                )

    if mode in {"auto", "easyocr"}:
        try:
            text = _ocr_with_easyocr(img)
            return OCRResult(
                status=AnalysisStatus.COMPLETED if text else AnalysisStatus.INCONCLUSIVE,
                engine_used="easyocr",
                extracted_text=text,
                notes="Text extracted locally via EasyOCR." if text else "No readable text found in image.",
            )
        except Exception as exc:
            logger.warning("EasyOCR failed: %s", exc)
            return OCRResult(
                status=AnalysisStatus.UNAVAILABLE,
                engine_used="easyocr",
                notes=f"EasyOCR failed: {exc}",
            )

    return OCRResult(
        status=AnalysisStatus.UNAVAILABLE,
        engine_used=mode,
        notes="No configured OCR engine available.",
    )
