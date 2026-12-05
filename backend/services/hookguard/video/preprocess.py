import shutil
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np

from backend.core.config import ROOT_DIR, settings

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".webm", ".mkv"}

# MediaPipe 468/478-landmark ROI indices matching NFI rPPG reference
FOREHEAD_LANDMARKS = [10, 67, 69, 104, 108, 109, 151, 299, 337, 338]
LEFT_CHEEK_LANDMARKS = [36, 47, 50, 100, 101, 116, 117, 118, 119, 123, 126, 147, 187, 203, 205, 206, 207, 216]
RIGHT_CHEEK_LANDMARKS = [266, 280, 329, 330, 346, 347, 348, 355, 371, 411, 423, 425, 426, 427, 436]

_LANDMARKER_PATH = ROOT_DIR / "research" / "video_deepfake" / "face_landmarker.task"
_LANDMARKER_LOCK = threading.Lock()
_FACE_LANDMARKER = None
_HAAR_CASCADE = None


def _get_face_landmarker():
    global _FACE_LANDMARKER
    if _FACE_LANDMARKER is not None:
        return _FACE_LANDMARKER
    if not _LANDMARKER_PATH.exists():
        return None
    try:
        import mediapipe as mp  # noqa: WPS433
        from mediapipe.tasks import python as mp_tasks  # noqa: WPS433
        from mediapipe.tasks.python import vision  # noqa: WPS433

        options = vision.FaceLandmarkerOptions(
            base_options=mp_tasks.BaseOptions(model_asset_path=str(_LANDMARKER_PATH)),
            running_mode=vision.RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
        )
        _FACE_LANDMARKER = vision.FaceLandmarker.create_from_options(options)
        return _FACE_LANDMARKER
    except Exception:
        return None


def _get_haar_cascade():
    global _HAAR_CASCADE
    if _HAAR_CASCADE is None:
        _HAAR_CASCADE = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
    return _HAAR_CASCADE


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
    landmark_method: str = "mediapipe_face_landmarker"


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


def _resize_max_width(frame_rgb: np.ndarray, max_w: int = 360) -> np.ndarray:
    h, w = frame_rgb.shape[:2]
    if w <= max_w:
        return frame_rgb
    scale = max_w / float(w)
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(frame_rgb, (max_w, new_h), interpolation=cv2.INTER_AREA)


def prewarm_video_models() -> None:
    """Pre-initialize MediaPipe FaceLandmarker at startup so first live rPPG call is fast."""
    _get_face_landmarker()
    _get_haar_cascade()


def extract_video_features(
    raw_bytes: bytes,
    filename: str,
    max_classifier_frames: int = 16,
    max_rppg_seconds: float = 15.0,
    landmark_stride: int = 2,
) -> ExtractedVideoData:
    """Validate video bytes and extract face crops + fast MediaPipe facial ROI RGB time series."""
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
        if fps <= 1.0 or fps > 120.0:
            fps = 25.0

        max_rppg_frames = min(
            total_frames if total_frames > 0 else int(fps * max_rppg_seconds),
            int(fps * max_rppg_seconds),
        )
        sample_stride = max(1, max_rppg_frames // max(1, max_classifier_frames))

        landmarker = _get_face_landmarker()
        haar = _get_haar_cascade()
        landmark_method = "mediapipe_face_landmarker" if landmarker is not None else "opencv_haar_fallback"

        data = ExtractedVideoData(
            fps=round(fps, 2),
            total_frames=total_frames,
            duration_seconds=round(total_frames / fps, 2) if total_frames > 0 else 0.0,
            landmark_method=landmark_method,
        )

        # Cache last detected landmark polygons so every 2nd frame skips heavy inference while keeping full FPS
        last_polys: Optional[Tuple[np.ndarray, np.ndarray, np.ndarray]] = None
        last_norm_box: Optional[Tuple[float, float, float, float]] = None

        import mediapipe as mp  # noqa: WPS433

        frame_idx = 0
        try:
            while frame_idx < max_rppg_frames:
                ok, frame_bgr = cap.read()
                if not ok:
                    break
                data.total_rppg_frames += 1
                frame_rgb_full = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                small_rgb = _resize_max_width(frame_rgb_full, max_w=360)
                sh, sw = small_rgb.shape[:2]

                need_classifier_crop = (
                    max_classifier_frames > 0
                    and frame_idx % sample_stride == 0
                    and len(data.classifier_frames) < max_classifier_frames
                )

                # Run landmark / face detector every landmark_stride frames or when no cached face yet
                if frame_idx % max(1, landmark_stride) == 0 or last_polys is None or need_classifier_crop:
                    if landmarker is not None:
                        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(small_rgb))
                        with _LANDMARKER_LOCK:
                            res = landmarker.detect(mp_img)
                        if res.face_landmarks:
                            lms = res.face_landmarks[0]
                            xs = np.array([lm.x * sw for lm in lms])
                            ys = np.array([lm.y * sh for lm in lms])

                            x0_n = max(0.0, float((xs.min() - 0.12 * (xs.max() - xs.min())) / sw))
                            y0_n = max(0.0, float((ys.min() - 0.18 * (ys.max() - ys.min())) / sh))
                            x1_n = min(1.0, float((xs.max() + 0.12 * (xs.max() - xs.min())) / sw))
                            y1_n = min(1.0, float((ys.max() + 0.10 * (ys.max() - ys.min())) / sh))
                            last_norm_box = (x0_n, y0_n, x1_n, y1_n)

                            last_polys = (
                                np.array([[xs[i], ys[i]] for i in FOREHEAD_LANDMARKS]),
                                np.array([[xs[i], ys[i]] for i in LEFT_CHEEK_LANDMARKS]),
                                np.array([[xs[i], ys[i]] for i in RIGHT_CHEEK_LANDMARKS]),
                            )
                        else:
                            last_polys = None
                            last_norm_box = None
                    else:
                        gray = cv2.cvtColor(small_rgb, cv2.COLOR_RGB2GRAY)
                        faces = haar.detectMultiScale(gray, 1.2, 4)
                        if len(faces) > 0:
                            x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                            last_norm_box = (x / sw, y / sh, (x + fw) / sw, (y + fh) / sh)
                            fh_pts = np.array(
                                [
                                    [x + 0.25 * fw, y + 0.08 * fh],
                                    [x + 0.75 * fw, y + 0.08 * fh],
                                    [x + 0.75 * fw, y + 0.28 * fh],
                                    [x + 0.25 * fw, y + 0.28 * fh],
                                ]
                            )
                            lc_pts = np.array(
                                [
                                    [x + 0.15 * fw, y + 0.45 * fh],
                                    [x + 0.38 * fw, y + 0.45 * fh],
                                    [x + 0.38 * fw, y + 0.68 * fh],
                                    [x + 0.15 * fw, y + 0.68 * fh],
                                ]
                            )
                            rc_pts = np.array(
                                [
                                    [x + 0.62 * fw, y + 0.45 * fh],
                                    [x + 0.85 * fw, y + 0.45 * fh],
                                    [x + 0.85 * fw, y + 0.68 * fh],
                                    [x + 0.62 * fw, y + 0.68 * fh],
                                ]
                            )
                            last_polys = (fh_pts, lc_pts, rc_pts)
                        else:
                            last_polys = None
                            last_norm_box = None

                if last_polys is not None:
                    fh_rgb = _roi_mean_rgb(small_rgb, last_polys[0])
                    lc_rgb = _roi_mean_rgb(small_rgb, last_polys[1])
                    rc_rgb = _roi_mean_rgb(small_rgb, last_polys[2])
                    if fh_rgb is not None and lc_rgb is not None and rc_rgb is not None:
                        data.tracked_face_frames += 1
                        data.roi_rgb_series["forehead"].append(fh_rgb)
                        data.roi_rgb_series["left_cheek"].append(lc_rgb)
                        data.roi_rgb_series["right_cheek"].append(rc_rgb)
                        data.brightness_values.append(float((fh_rgb.mean() + lc_rgb.mean() + rc_rgb.mean()) / 3.0))

                if need_classifier_crop and last_norm_box is not None:
                    fh_full, fw_full = frame_rgb_full.shape[:2]
                    x0 = max(0, int(last_norm_box[0] * fw_full))
                    y0 = max(0, int(last_norm_box[1] * fh_full))
                    x1 = min(fw_full, int(last_norm_box[2] * fw_full))
                    y1 = min(fh_full, int(last_norm_box[3] * fh_full))
                    if x1 > x0 and y1 > y0:
                        data.classifier_frames.append(
                            (frame_idx, round(frame_idx / fps, 2), frame_rgb_full[y0:y1, x0:x1])
                        )

                frame_idx += 1
        finally:
            cap.release()

        if data.duration_seconds == 0.0 and data.total_rppg_frames > 0:
            data.duration_seconds = round(data.total_rppg_frames / fps, 2)
        return data
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
