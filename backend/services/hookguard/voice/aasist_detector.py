import json
import sys
from pathlib import Path
from typing import Optional

import numpy as np

from backend.core.config import ROOT_DIR, settings
from backend.core.logging import logger
from backend.schemas.common import AnalysisStatus
from backend.schemas.multimodal import AASISTAssessment

_AASIST_REPO_DIR = ROOT_DIR / "research" / "audio_deepfake" / "aasist_repo"
_AASIST_CONF_PATH = _AASIST_REPO_DIR / "config" / "AASIST.conf"


def _pad_waveform(x: np.ndarray, max_len: int = 64600) -> np.ndarray:
    """Match official AASIST data_utils.pad() tiling/truncation to 64600 samples."""
    x_len = x.shape[0]
    if x_len >= max_len:
        return x[:max_len]
    num_repeats = int(max_len / max(x_len, 1)) + 1
    padded = np.tile(x, (1, num_repeats))[:, :max_len][0]
    return padded


class AASISTDetector:
    """Lazy-loading wrapper around official clovaai/aasist anti-spoofing model."""

    def __init__(self) -> None:
        self._model = None
        self._device = None
        self._load_error: Optional[str] = None
        self._nb_samp = 64600

    def _ensure_loaded(self) -> bool:
        if self._model is not None:
            return True
        if self._load_error is not None:
            return False

        try:
            import torch  # noqa: WPS433

            weights_path = Path(settings.aasist_weights_path)
            if not weights_path.is_absolute():
                weights_path = ROOT_DIR / weights_path

            if not _AASIST_REPO_DIR.exists() or not _AASIST_CONF_PATH.exists():
                self._load_error = "AASIST model repository/config not found under research/audio_deepfake/aasist_repo."
                return False
            if not weights_path.exists():
                self._load_error = f"AASIST pretrained checkpoint missing at {weights_path}."
                return False

            if str(_AASIST_REPO_DIR) not in sys.path:
                sys.path.insert(0, str(_AASIST_REPO_DIR))

            from models.AASIST import Model as AASISTModel  # type: ignore

            with open(_AASIST_CONF_PATH, "r", encoding="utf-8") as fh:
                conf = json.load(fh)
            model_cfg = conf["model_config"]
            self._nb_samp = int(model_cfg.get("nb_samp", 64600))

            pref = settings.model_device.lower()
            use_cuda = (pref == "cuda" or pref == "auto") and torch.cuda.is_available()
            device = torch.device("cuda" if use_cuda else "cpu")

            model = AASISTModel(model_cfg)
            state_dict = torch.load(str(weights_path), map_location=device, weights_only=True)
            model.load_state_dict(state_dict)
            model.to(device)
            model.eval()

            self._model = model
            self._device = device
            logger.info("Loaded AASIST model on %s from %s", device, weights_path.name)
            return True
        except Exception as exc:
            self._load_error = f"Unable to initialize AASIST model: {exc}"
            logger.warning(self._load_error)
            return False

    def infer(self, waveform_16k: np.ndarray) -> AASISTAssessment:
        """Run AASIST inference on normalized 16 kHz mono float32 waveform."""
        if not self._ensure_loaded():
            return AASISTAssessment(
                status=AnalysisStatus.UNAVAILABLE,
                assessment=self._load_error or "AASIST model is unavailable.",
            )

        if len(waveform_16k) == 0:
            return AASISTAssessment(
                status=AnalysisStatus.INCONCLUSIVE,
                assessment="Empty waveform cannot be evaluated.",
            )

        import torch  # noqa: WPS433

        nb_samp = self._nb_samp
        hop = nb_samp // 2
        windows = []
        if len(waveform_16k) <= nb_samp:
            windows.append(_pad_waveform(waveform_16k, nb_samp))
        else:
            for start in range(0, max(1, len(waveform_16k) - nb_samp + 1), hop):
                windows.append(waveform_16k[start : start + nb_samp])
                if len(windows) >= 10:
                    break

        batch = torch.tensor(np.stack(windows), dtype=torch.float32, device=self._device)
        with torch.no_grad():
            _, logits = self._model(batch)
            probs = torch.softmax(logits, dim=-1)

        # In clovaai/aasist data_utils.py: index 0 = spoof, index 1 = bonafide
        mean_logits = logits.mean(dim=0).detach().cpu().tolist()
        mean_spoof_prob = float(probs[:, 0].mean().detach().cpu().item())

        raw_spoof = float(mean_logits[0])
        raw_bonafide = float(mean_logits[1])

        if mean_spoof_prob >= 0.70:
            assessment = (
                "Elevated synthetic-speech indicators detected by AASIST across evaluated audio windows "
                "(uncalibrated anti-spoofing output)."
            )
        elif mean_spoof_prob >= 0.40:
            assessment = (
                "Inconclusive / borderline AASIST anti-spoofing output; background noise, compression, "
                "or microphone distortion may be influencing the signal."
            )
        else:
            assessment = (
                "No strong synthetic-speech indicators detected by AASIST; note that unseen synthesis "
                "models or heavy telephony compression can reduce sensitivity."
            )

        status = AnalysisStatus.INCONCLUSIVE if 0.40 <= mean_spoof_prob < 0.70 else AnalysisStatus.COMPLETED

        return AASISTAssessment(
            status=status,
            windows_evaluated=len(windows),
            raw_spoof_logit=round(raw_spoof, 4),
            raw_bonafide_logit=round(raw_bonafide, 4),
            uncalibrated_spoof_score=round(mean_spoof_prob, 4),
            assessment=assessment,
        )


aasist_detector = AASISTDetector()
