from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.signal import butter, filtfilt, welch

from backend.schemas.common import AnalysisStatus, SignalQuality
from backend.schemas.multimodal import BioShieldRPPGAssessment, RPPGMethodResult
from backend.services.hookguard.video.preprocess import ExtractedVideoData

LOW_HZ = 0.7   # 42 BPM
HIGH_HZ = 3.5  # 210 BPM


def _bandpass_bvp(sig: np.ndarray, fps: float) -> np.ndarray:
    if len(sig) < 15 or fps <= 2.0 * HIGH_HZ:
        return sig - np.mean(sig)
    nyq = fps / 2.0
    low = max(0.01, LOW_HZ / nyq)
    high = min(0.99, HIGH_HZ / nyq)
    if low >= high:
        return sig - np.mean(sig)
    b, a = butter(3, [low, high], btype="bandpass")
    return filtfilt(b, a, sig)


def _pos_bvp(rgb: np.ndarray, fps: float) -> np.ndarray:
    """Plane-Orthogonal-to-Skin (POS) algorithm (Wang et al., 2017)."""
    n = rgb.shape[0]
    win_len = max(16, int(round(1.6 * fps)))
    h_out = np.zeros(n, dtype=np.float64)
    proj = np.array([[0.0, 1.0, -1.0], [-2.0, 1.0, 1.0]], dtype=np.float64)

    for start in range(0, n):
        end = start + win_len
        if end > n:
            break
        c_win = rgb[start:end]
        means = np.mean(c_win, axis=0)
        means[means == 0] = 1.0
        c_norm = c_win / means
        s = (proj @ c_norm.T).T
        std_s1 = np.std(s[:, 1])
        alpha = (np.std(s[:, 0]) / std_s1) if std_s1 > 1e-8 else 0.0
        h_win = s[:, 0] + alpha * s[:, 1]
        h_out[start:end] += h_win - np.mean(h_win)

    return _bandpass_bvp(h_out, fps)


def _chrom_bvp(rgb: np.ndarray, fps: float) -> np.ndarray:
    """Chrominance-based rPPG (CHROM) algorithm (de Haan & Jeanne, 2013)."""
    means = np.mean(rgb, axis=0)
    means[means == 0] = 1.0
    rgb_n = rgb / means
    xs = 3.0 * rgb_n[:, 0] - 2.0 * rgb_n[:, 1]
    ys = 1.5 * rgb_n[:, 0] + rgb_n[:, 1] - 1.5 * rgb_n[:, 2]
    xf = _bandpass_bvp(xs, fps)
    yf = _bandpass_bvp(ys, fps)
    std_yf = np.std(yf)
    alpha = (np.std(xf) / std_yf) if std_yf > 1e-8 else 0.0
    return xf - alpha * yf


def _estimate_hr_and_snr(bvp: np.ndarray, fps: float) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    if len(bvp) < max(30, int(fps * 2)):
        return None, None, None
    nperseg = min(len(bvp), int(fps * 8))
    freqs, psd = welch(bvp, fs=fps, nperseg=nperseg)
    mask = (freqs >= LOW_HZ) & (freqs <= HIGH_HZ)
    if not np.any(mask):
        return None, None, None

    band_freqs = freqs[mask]
    band_psd = psd[mask]
    total_band_power = float(np.sum(band_psd))
    if total_band_power <= 1e-12:
        return None, None, None

    peak_idx = int(np.argmax(band_psd))
    peak_hz = float(band_freqs[peak_idx])
    peak_bpm = round(peak_hz * 60.0, 1)

    sig_mask = (np.abs(band_freqs - peak_hz) <= 0.2) | (np.abs(band_freqs - 2.0 * peak_hz) <= 0.2)
    sig_power = float(np.sum(band_psd[sig_mask]))
    noise_power = float(np.sum(band_psd[~sig_mask]))
    snr_db = round(float(10.0 * np.log10(sig_power / max(noise_power, 1e-12))), 2)
    peak_ratio = round(sig_power / total_band_power, 3)
    return peak_bpm, snr_db, peak_ratio


def analyze_bioshield_rppg(video_data: ExtractedVideoData) -> BioShieldRPPGAssessment:
    """Estimate pulse periodicity from forehead and cheek RGB time series and assess signal quality."""
    fps = video_data.fps
    tracked = video_data.tracked_face_frames
    total = max(1, video_data.total_rppg_frames)
    face_ratio = tracked / total
    duration = tracked / fps if fps > 0 else 0.0

    quality_reasons: List[str] = []
    if fps < 15.0:
        quality_reasons.append(f"Frame rate ({fps:.1f} FPS) is below 15 FPS minimum for reliable rPPG.")
    if duration < 4.0 or tracked < 60:
        quality_reasons.append(f"Tracked face duration ({duration:.1f}s, {tracked} frames) is too short (< 4.0s).")
    if face_ratio < 0.70:
        quality_reasons.append(f"Face tracking stability is low ({face_ratio * 100:.0f}% of frames).")
    if video_data.brightness_values:
        mean_bright = float(np.mean(video_data.brightness_values))
        if mean_bright < 35.0:
            quality_reasons.append("Very dark facial lighting reduces skin-color pulse visibility.")
        elif mean_bright > 235.0:
            quality_reasons.append("Overexposed facial lighting clips RGB color channels.")

    rois_present = [k for k, v in video_data.roi_rgb_series.items() if len(v) >= 30]
    if not rois_present or duration < 4.0 or fps < 15.0 or face_ratio < 0.50:
        return BioShieldRPPGAssessment(
            status=AnalysisStatus.INCONCLUSIVE,
            signal_quality=SignalQuality.INSUFFICIENT,
            fps=fps,
            duration_seconds=round(duration, 2),
            tracked_frames=tracked,
            rois_extracted=rois_present,
            quality_reasons=quality_reasons or ["Insufficient continuous facial ROI signal for rPPG estimation."],
            assessment=(
                "BioShield rPPG is inconclusive because video signal quality or duration is insufficient. "
                "This does NOT indicate a deepfake."
            ),
        )

    # Combine available skin ROIs equally for primary POS / CHROM estimates
    min_len = min(len(video_data.roi_rgb_series[r]) for r in rois_present)
    stacked = np.mean([np.array(video_data.roi_rgb_series[r][:min_len]) for r in rois_present], axis=0)

    pos_sig = _pos_bvp(stacked, fps)
    chrom_sig = _chrom_bvp(stacked, fps)
    pos_bpm, pos_snr, pos_ratio = _estimate_hr_and_snr(pos_sig, fps)
    chrom_bpm, chrom_snr, chrom_ratio = _estimate_hr_and_snr(chrom_sig, fps)

    roi_bpms: Dict[str, Optional[float]] = {}
    for roi in rois_present:
        roi_arr = np.array(video_data.roi_rgb_series[roi][:min_len])
        bpm_r, _, _ = _estimate_hr_and_snr(_pos_bvp(roi_arr, fps), fps)
        roi_bpms[roi] = bpm_r

    best_snr = max([s for s in (pos_snr, chrom_snr) if s is not None], default=-99.0)
    if best_snr < -3.0:
        quality_reasons.append(f"Low rPPG spectral SNR ({best_snr:.1f} dB) due to compression, motion, or noise.")

    if quality_reasons and best_snr < 0.0:
        sig_quality = SignalQuality.INSUFFICIENT
        status = AnalysisStatus.INCONCLUSIVE
        assessment = (
            "rPPG pulse periodicity could not be reliably separated from noise/compression; "
            "marked inconclusive (missing pulse does not prove synthetic video)."
        )
    elif quality_reasons or best_snr < 2.0:
        sig_quality = SignalQuality.DEGRADED
        status = AnalysisStatus.COMPLETED
        assessment = (
            f"Weak/degraded pulse-band signal observed (POS ~{pos_bpm} BPM, CHROM ~{chrom_bpm} BPM; "
            f"SNR {best_snr:.1f} dB). Treat strictly as low-confidence supporting evidence."
        )
    else:
        sig_quality = SignalQuality.SUFFICIENT
        status = AnalysisStatus.COMPLETED
        assessment = (
            f"Coherent physiological pulse-band periodicity observed across facial ROIs "
            f"(POS ~{pos_bpm} BPM, CHROM ~{chrom_bpm} BPM; SNR {best_snr:.1f} dB)."
        )

    return BioShieldRPPGAssessment(
        status=status,
        signal_quality=sig_quality,
        fps=fps,
        duration_seconds=round(duration, 2),
        tracked_frames=tracked,
        rois_extracted=rois_present,
        pos_result=RPPGMethodResult(method="POS", estimated_bpm=pos_bpm, spectral_snr_db=pos_snr, peak_power_ratio=pos_ratio),
        chrom_result=RPPGMethodResult(method="CHROM", estimated_bpm=chrom_bpm, spectral_snr_db=chrom_snr, peak_power_ratio=chrom_ratio),
        roi_bpm_estimates=roi_bpms,
        quality_reasons=quality_reasons,
        assessment=assessment,
    )
