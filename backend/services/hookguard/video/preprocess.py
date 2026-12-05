import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from backend.core.config import settings

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".webm", ".mkv"}

# MediaPipe FaceMesh 468-landmark ROI indices matching NFI rPPG reference
FOREHEAD_LANDMARKS = [10, 67, 69, 104, 108, 109, 151, 299, 337, 338]
LEFT_CHEEK_LANDMARKS = [36, 47, 50, 100, 101, 116, 117, 118, 119, 123, 126, 147, 187, 203, 205, 206, 207, 216]
RIGHT_CHEEK_LANDMARKS = [266, 280, 329, 330, 346, 347, 348, 355, 371, 411, 423, 425, 426, 427, 436]


@dataclass
class ExtractedVideoData:
    fps: float
    total_frames: int
    duration_seconds: float
    classifier_frames: List[Tuple[int, float, np.ndarray]] = field(default_factory=list)
    roi_rgb_series: Dict[str, List[np.ndarray]] = field(
        default_factory=lambda: {"forehead": [], "left_cheek": [], "right_cheek": []}
    )
    tracked_face_frames: int = 0
    total_rppg_frames: int = 0
    brightness_values: List[float] = field(default_factory=list)
    landmark_method: str = "mediapipe_facemesh"


def _roi_mean_rgb(frame_rgb: np.ndarray, pts: np.ndarray) -> Optional[np.ndarray]:
    if len(pts) < 3:
        return None
    h, w = frame_rgb.shape[:2]
    hull = cv2.convexHull(pts.astype(np.int32))
    x, y, bw, bh = cv2.boundingRect(hull)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(w, x + bw), min(h, y + bh)
    if x1 <= x0 or y1 <= y0:
        return None

    mask = np.zeros((y1 - y0, x1 - x0), dtype=np.uint8)
    shifted = hull - np.array([[x0, y0]])
    cv2.fillConvexPoly(mask, shifted, 255)
    patch = frame_rgb[y0:y1, x0:x1]
    pixels = patch[mask > 0]
    if len(pixels) == 0:
        return None
    return pixels.mean(axis=0).astype(np.float64)


def extract_video_features(
    raw_bytes: bytes,
    filename: str,
    max_classifier_frames: int = 16,
    max_rppg_seconds: float = 15.0,
) -> ExtractedVideoData:
    """Validate video bytes and extract face crops + MediaPipe facial ROI RGB time series."""
    if not raw_bytes:
        raise ValueError("Uploaded video file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(f"Video file exceeds maximum size limit of {settings.max_upload_mb} MB.")

    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        raise ValueError(
            f"Unsupported video format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_VIDEO_EXTENSIONS))}."
        )

    tmp_dir = tempfile.mkdtemp(prefix="fs_video_")
    video_path = Path(tmp_dir) / f"input{ext}"
    try:
        video_path.write_bytes(raw_bytes)
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError("Could not decode uploaded video file.")

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if fps <= 1.0:
            fps = 25.0

        max_rppg_frames = min(total_frames if total_frames > 0 else int(fps * max_rppg_seconds), int(fps * max_rppg_seconds))
        sample_stride = max(1, max_rppg_frames // max_classifier_frames)

        import mediapipe as mp  # noqa: WPS433

        face_mesh = None
        landmark_method = "mediapipe_facemesh"
        if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
            face_mesh = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                refine_landmarks=False,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
            )
        else:
            landmark_method = "opencv_haar_fallback"

        haar = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")

        data = ExtractedVideoData(
            fps=round(fps, 2),
            total_frames=total_frames,
            duration_seconds=round(total_frames / fps, 2) if total_frames > 0 else 0.0,
            landmark_method=landmark_method,
        )

        frame_idx = 0
        try:
            while frame_idx < max_rppg_frames:
                ok, frame_bgr = cap.read()
                if not ok:
                    break
                data.total_rppg_frames += 1
                frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                h, w = frame_rgb.shape[:2]

                face_crop: Optional[np.ndarray] = None
                if face_mesh is not None:
                    res = face_mesh.process(frame_rgb)
                    if res.multi_face_landmarks:
                        lms = res.multi_face_landmarks[0].landmark
                        xs = np.array([lm.x * w for lm in lms])
                        ys = np.array([lm.y * h for lm in lms])

                        # Face bounding box with margin for classifier
                        x0 = max(0, int(xs.min() - 0.12 * (xs.max() - xs.min())))
                        y0 = max(0, int(ys.min() - 0.18 * (ys.max() - ys.min())))
                        x1 = min(w, int(xs.max() + 0.12 * (xs.max() - xs.min())))
                        y1 = min(h, int(ys.max() + 0.10 * (ys.max() - ys.min())))
                        if x1 > x0 and y1 > y0:
                            face_crop = frame_rgb[y0:y1, x0:x1]
                            data.brightness_values.append(float(face_crop.mean()))

                        fh_pts = np.array([[xs[i], ys[i]] for i in FOREHEAD_LANDMARKS])
                        lc_pts = np.array([[xs[i], ys[i]] for i in LEFT_CHEEK_LANDMARKS])
                        rc_pts = np.array([[xs[i], ys[i]] for i in RIGHT_CHEEK_LANDMARKS])

                        fh_rgb = _roi_mean_rgb(frame_rgb, fh_pts)
                        lc_rgb = _roi_mean_rgb(frame_rgb, lc_pts)
                        rc_rgb = _roi_mean_rgb(frame_rgb, rc_pts)

                        if fh_rgb is not None and lc_rgb is not None and rc_rgb is not None:
                            data.tracked_face_frames += 1
                            data.roi_rgb_series["forehead"].append(fh_rgb)
                            data.roi_rgb_series["left_cheek"].append(lc_rgb)
                            data.roi_rgb_series["right_cheek"].append(rc_rgb)
                else:
                    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
                    faces = haar.detectMultiScale(gray, 1.2, 5)
                    if len(faces) > 0:
                        x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                        face_crop = frame_rgb[y : y + fh, x : x + fw]
                        data.tracked_face_frames += 1
                        data.brightness_values.append(float(face_crop.mean()))
                        # Approximate forehead & cheeks geometrically when MediaPipe solutions absent
                        fh_patch = frame_rgb[y + int(0.08 * fh) : y + int(0.28 * fh), x + int(0.25 * fw) : x + int(0.75 * fw)]
                        lc_patch = frame_rgb[y + int(0.45 * fh) : y + int(0.68 * fh), x + int(0.15 * fw) : x + int(0.38 * fw)]
                        rc_patch = frame_rgb[y + int(0.45 * fh) : y + int(0.68 * fh), x + int(0.62 * fw) : x + int(0.85 * fw)]
                        if fh_patch.size and lc_patch.size and rc_patch.size:
                            data.roi_rgb_series["forehead"].append(fh_patch.mean(axis=(0, 1)))
                            data.roi_rgb_series["left_cheek"].append(lc_patch.mean(axis=(0, 1)))
                            data.roi_rgb_series["right_cheek"].append(rc_patch.mean(axis=(0, 1)))

                if face_crop is not None and frame_idx % sample_stride == 0 and len(data.classifier_frames) < max_classifier_frames:
                    data.classifier_frames.append((frame_idx, round(frame_idx / fps, 2), face_crop))

                frame_idx += 1
        finally:
            cap.release()
            if face_mesh is not None:
                face_mesh.close()

        if data.duration_seconds == 0.0 and data.total_rppg_frames > 0:
            data.duration_seconds = round(data.total_rppg_frames / fps, 2)
        return data
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
