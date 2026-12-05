import os
from typing import List, Optional

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
from PIL import Image

from backend.core.config import ROOT_DIR, settings
from backend.core.logging import logger
from backend.schemas.common import AnalysisStatus
from backend.schemas.multimodal import FrameDeepfakeScore, VideoDeepfakeAssessment
from backend.services.hookguard.video.preprocess import ExtractedVideoData

_LOCAL_EFFNET_PATH = ROOT_DIR / "research" / "video_deepfake" / "efficientnet_b0_ffpp_c23.pth"


class VideoDeepfakeDetector:
    """Lazy-loading research-backed frame deepfake classifier.

    Prefers the compact FaceForensics++ c23 EfficientNet-B0 checkpoint (15.58 MB)
    for fast CUDA/CPU & cloud deployment, falling back to HuggingFace ViT if absent.
    """

    def __init__(self) -> None:
        self._mode: Optional[str] = None  # "effnet_ffpp" | "hf_vit"
        self._processor = None
        self._transform = None
        self._model = None
        self._device = None
        self._fake_idx: int = 1
        self._model_label: str = "EfficientNet-B0 (FaceForensics++ C23)"
        self._load_error: Optional[str] = None

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        if self._load_error is not None:
            return False
        try:
            import torch  # noqa: WPS433
            import torch.nn as nn  # noqa: WPS433
            from torchvision import models, transforms  # noqa: WPS433

            pref = settings.model_device.lower()
            use_cuda = (pref == "cuda" or pref == "auto") and torch.cuda.is_available()
            device = torch.device("cuda" if use_cuda else "cpu")

            if _LOCAL_EFFNET_PATH.exists():
                state_dict = torch.load(str(_LOCAL_EFFNET_PATH), map_location=device, weights_only=True)
                model = models.efficientnet_b0(weights=None)
                model.classifier[1] = nn.Linear(model.classifier[1].in_features, 2)
                model.load_state_dict(state_dict)
                model.to(device)
                model.eval()

                self._mode = "effnet_ffpp"
                self._transform = transforms.Compose([
                    transforms.Resize((224, 224)),
                    transforms.ToTensor(),
                ])
                self._model = model
                self._device = device
                self._fake_idx = 1  # Xicor9/efficientnet-b0-ffpp-c23: 0=Real, 1=Fake
                self._model_label = "EfficientNet-B0 (FaceForensics++ C23)"
                logger.info("Loaded video deepfake classifier '%s' on %s", self._model_label, device)
                return True

            from transformers import AutoImageProcessor, AutoModelForImageClassification  # noqa: WPS433

            model_id = settings.video_deepfake_model_id
            processor = AutoImageProcessor.from_pretrained(model_id)
            model = AutoModelForImageClassification.from_pretrained(model_id)
            model.to(device)
            model.eval()

            id2label = {int(k): str(v).lower() for k, v in model.config.id2label.items()}
            fake_idx = 0
            for idx, lbl in id2label.items():
                if "fake" in lbl or "deepfake" in lbl or "spoof" in lbl:
                    fake_idx = idx
                    break

            self._mode = "hf_vit"
            self._processor = processor
            self._model = model
            self._device = device
            self._fake_idx = fake_idx
            self._model_label = model_id
            logger.info("Loaded video deepfake classifier '%s' on %s", model_id, device)
            return True
        except Exception as exc:
            self._load_error = f"Unable to load video deepfake model: {exc}"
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
                model_name=self._model_label,
                faces_detected_ratio=faces_ratio,
                assessment="No trackable faces were detected in sampled video frames; deepfake classification inconclusive.",
            )

        if not self._ensure_loaded():
            return VideoDeepfakeAssessment(
                status=AnalysisStatus.UNAVAILABLE,
                model_name=self._model_label,
                faces_detected_ratio=faces_ratio,
                assessment=self._load_error or "Video deepfake classifier is unavailable.",
            )

        import torch  # noqa: WPS433

        pil_images = [Image.fromarray(crop).convert("RGB") for _, _, crop in video_data.classifier_frames]
        with torch.no_grad():
            if self._mode == "effnet_ffpp":
                batch = torch.stack([self._transform(img) for img in pil_images]).to(self._device)
                logits = self._model(batch)
                probs = torch.softmax(logits, dim=-1)
            else:
                inputs = self._processor(images=pil_images, return_tensors="pt").to(self._device)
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
            model_name=self._model_label,
            frames_evaluated=len(frame_results),
            faces_detected_ratio=faces_ratio,
            mean_fake_score=round(mean_score, 4),
            max_fake_score=round(max_score, 4),
            frame_scores=frame_results,
            assessment=assessment,
        )


video_deepfake_detector = VideoDeepfakeDetector()
