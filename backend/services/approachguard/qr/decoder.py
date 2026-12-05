import io
from typing import List

import cv2
import numpy as np
from PIL import Image

from backend.core.config import settings


def decode_qr_bytes(raw_bytes: bytes) -> List[str]:
    """Safely decode QR code image bytes locally without ever opening or executing payloads."""
    if not raw_bytes:
        raise ValueError("Uploaded QR image is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(f"QR image exceeds maximum size limit of {settings.max_upload_mb} MB.")

    img = Image.open(io.BytesIO(raw_bytes))
    img.verify()
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    arr = np.array(img)

    payloads: List[str] = []

    try:
        import zxingcpp  # noqa: WPS433

        results = zxingcpp.read_barcodes(arr)
        for res in results:
            if res.text and res.text not in payloads:
                payloads.append(res.text.strip())
    except Exception:
        pass

    if not payloads:
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        detector = cv2.QRCodeDetector()
        text, _, _ = detector.detectAndDecode(bgr)
        if text and text.strip():
            payloads.append(text.strip())

    return payloads
