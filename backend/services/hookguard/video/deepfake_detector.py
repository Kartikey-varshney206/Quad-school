from typing import List, Optional

from PIL import Image

from backend.core.config import settings
from backend.core.logging import logger
from backend.schemas.common import AnalysisStatus
from backend.schemas.multimodal import FrameDeepfakeScore, VideoDeepfakeAssessment
from backend.services.hookguard.video.preprocess import ExtractedVideoData


class VideoDeepfakeDetector:
    """Lazy-loading research-backed frame deepfake classifier (ViT real-vs-deepfake)."""

    def __init__(self) -> None:
        self._processor = None
        self._model = None
        self._device = None
        self._fake_idx: Optional[int] = None
        self._load_error: Optional[str] = None

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        if self._load_error is not None:
            return False
        try:
            import torch  # noqa: WPS433
            from transformers import AutoImageProcessor, AutoModelForImageClassification  # noqa: WPS433

            model_id = settings.video_deepfake_model_id
            pref = settings.model_device.lower()
            use_cuda = (pref == "cuda" or pref == "auto") and torch.cuda.is_available()
            device = torch.device("cuda" if use_cuda else "cpu")

            processor = AutoImageProcessor.from_pretrained(model_id)
            model = AutoModelForImageClassification.from_pretrained(model_id)
            model.to(device)
            model.eval()

            id2label = {int(k): str(v).lower() for k, v in model.config.id2label.items()}
            fake_idx = None
            for idx, lbl in id2label.items():
                if "fake" in lbl or "deepfake" in lbl or "spoof" in lbl:
                    fake_idx = idx
                    break
            if fake_idx is None:
                fake_idx = 0

            self._processor = processor
            self._model = model
            self._device = device
            self._fake_idx = fake_idx
            logger.info("Loaded video deepfake classifier '%s' on %s (labels=%s)", model_id, device, id2label)
            return True
        except Exception as exc:
            self._load_error = f"Unable to load video deepfake model '{settings.video_deepfake_model_id}': {exc}"
            logger.warning(self._load_error)
            return False

    def infer(self, video_data: ExtractedVideoData) -> VideoDeepfakeAssessment:
        faces_ratio = (
            round(video_data.tracked_face_frames / max(1, video_data.total_rppg_frames), 3)
            if video_data.total_rppg_frames
            else 0.0
        )

        if not video_data.classifier_frames:
            return VideoDeepfakeAssessment(
                status=AnalysisStatus.INCONCLUSIVE,
                model_name=settings.video_deepfake_model_id,
                faces_detected_ratio=faces_ratio,
                assessment="No trackable faces were detected in sampled video frames; deepfake classification inconclusive.",
            )

        if not self._ensure_loaded():
            return VideoDeepfakeAssessment(
                status=AnalysisStatus.UNAVAILABLE,
                model_name=settings.video_deepfake_model_id,
                faces_detected_ratio=faces_ratio,
                assessment=self._load_error or "Video deepfake classifier is unavailable.",
            )

        import torch  # noqa: WPS433

        pil_images = [Image.fromarray(crop) for _, _, crop in video_data.classifier_frames]
        inputs = self._processor(images=pil_images, return_tensors="pt").to(self._device)
        with torch.no_grad():
            outputs = self._model(**inputs)
            probs = torch.softmax(outputs.logits, dim=-1)

        fake_scores = probs[:, self._fake_idx].detach().cpu().tolist()
        frame_results: List[FrameDeepfakeScore] = [
            FrameDeepfakeScore(
                frame_index=f_idx,
                timestamp_sec=ts,
                uncalibrated_fake_score=round(float(score), 4),
            )
            for (f_idx, ts, _), score in zip(video_data.classifier_frames, fake_scores)
        ]

        mean_score = float(sum(fake_scores) / len(fake_scores))
        max_score = float(max(fake_scores))

        if mean_score >= 0.70:
            status = AnalysisStatus.COMPLETED
            assessment = "Elevated visual manipulation indicators detected across sampled face crops."
        elif mean_score >= 0.40:
            status = AnalysisStatus.INCONCLUSIVE
            assessment = "Borderline or mixed frame-level deepfake classifier scores; treat as inconclusive."
        else:
            status = AnalysisStatus.COMPLETED
            assessment = "No strong frame-level deepfake artifacts detected by the visual classifier."

        return VideoDeepfakeAssessment(
            status=status,
            model_name=settings.video_deepfake_model_id,
            frames_evaluated=len(frame_results),
            faces_detected_ratio=faces_ratio,
            mean_fake_score=round(mean_score, 4),
            max_fake_score=round(max_score, 4),
            frame_scores=frame_results,
            assessment=assessment,
        )


video_deepfake_detector = VideoDeepfakeDetector()
