"""
HRV-Analyse und Stress-Score-Berechnung.

Berechnet aus den erkannten Herzschlägen (Peaks) die Heart Rate Variability
(HRV) und leitet daraus einen Stress-Score (0–100) ab.

HRV-Metriken:
- RMSSD: Root Mean Square of Successive Differences (Parasympathikus-Aktivität)
- SDNN: Standard Deviation of NN-Intervals (Gesamtvariabilität)
- LF/HF Ratio: Low Frequency / High Frequency Power (Sympathikus/Parasympathikus-Balance)

Stress-Score-Logik:
- Niedriger RMSSD → höherer Stress (weniger Erholung)
- Niedriger SDNN → höherer Stress (weniger Anpassungsfähigkeit)
- Hoher LF/HF Ratio → höherer Stress (Sympathikus-Dominanz)
"""

import numpy as np
from scipy.signal import welch
from dataclasses import dataclass


@dataclass
class HRVResult:
    """Ergebnis der HRV-Analyse."""
    rmssd_ms: float       # RMSSD in Millisekunden
    sdnn_ms: float        # SDNN in Millisekunden
    lf_hf_ratio: float    # LF/HF-Verhältnis
    stress_score: int      # Stress-Score 0–100
    stress_level: str      # "niedrig", "mittel", "hoch"
    mean_rr_ms: float     # Mittlerer RR-Abstand in ms
    nn_intervals: list[float]  # NN-Intervalle in ms


def _compute_nn_intervals(peak_indices: list[int], fps: float) -> np.ndarray:
    """
    Berechnet die NN-Intervalle (Normal-to-Normal) aus den Peak-Positionen.

    NN-Intervalle sind die Zeitabstände zwischen aufeinanderfolgenden
    Herzschlägen in Millisekunden.

    Args:
        peak_indices: Frame-Indizes der erkannten Peaks.
        fps: Framerate des Videos.

    Returns:
        Array mit NN-Intervallen in Millisekunden.

    Raises:
        ValueError: Wenn zu wenige Peaks vorhanden sind.
    """
    if len(peak_indices) < 3:
        raise ValueError(
            f"Zu wenige Herzschläge erkannt ({len(peak_indices)}). "
            "Mindestens 3 werden für die HRV-Analyse benötigt."
        )

    peaks = np.array(peak_indices)
    rr_intervals = np.diff(peaks) / fps * 1000  # In Millisekunden

    # Artefakt-Entfernung: Intervalle außerhalb 300–1500 ms filtern
    # (entspricht 40–200 BPM)
    valid = (rr_intervals >= 300) & (rr_intervals <= 1500)

    if valid.sum() < 2:
        raise ValueError(
            "Zu wenige gültige RR-Intervalle nach Artefakt-Filterung. "
            "Das Video enthält möglicherweise zu viel Bewegung."
        )

    return rr_intervals[valid]


def _compute_rmssd(nn_intervals: np.ndarray) -> float:
    """
    RMSSD – Root Mean Square of Successive Differences.

    Misst die kurzfristige Variabilität (Parasympathikus-Aktivität).
    Höhere Werte = mehr Erholung = weniger Stress.
    Typische Werte: 20–80 ms (gesunde Erwachsene).
    """
    successive_diffs = np.diff(nn_intervals)
    return float(np.sqrt(np.mean(successive_diffs ** 2)))


def _compute_sdnn(nn_intervals: np.ndarray) -> float:
    """
    SDNN – Standard Deviation of NN-Intervals.

    Misst die Gesamtvariabilität des Herzrhythmus.
    Höhere Werte = mehr Anpassungsfähigkeit = weniger Stress.
    Typische Werte: 50–150 ms (gesunde Erwachsene).
    """
    return float(np.std(nn_intervals, ddof=1))


def _compute_lf_hf_ratio(nn_intervals: np.ndarray) -> float:
    """
    LF/HF Ratio via Welch-Periodogramm.

    - LF (0.04–0.15 Hz): Mischung aus Sympathikus und Parasympathikus
    - HF (0.15–0.40 Hz): Hauptsächlich Parasympathikus (Erholung)
    - LF/HF > 2: Sympathikus-Dominant (Stress)
    - LF/HF < 1: Parasympathikus-Dominant (Entspannung)

    Hinweis: Bei 30-Sekunden-Aufnahmen ist die LF/HF-Ratio weniger
    zuverlässig als bei längeren Aufnahmen (5+ Minuten). Wir nutzen
    sie als ergänzenden Indikator.
    """
    if len(nn_intervals) < 8:
        return 1.0  # Nicht genug Daten → neutraler Wert

    # Interpolation auf gleichmäßiges Zeitraster (4 Hz)
    fs = 4.0
    # Zeitpunkte: kumulierte Intervalle, startend bei 0
    time_points = np.concatenate([[0], np.cumsum(nn_intervals[:-1])]) / 1000.0
    total_duration = time_points[-1]

    if total_duration < 5:
        return 1.0  # Zu kurzes Signal

    # Gleichmäßige Zeitachse
    t_uniform = np.arange(0, total_duration, 1/fs)
    nn_interp = np.interp(t_uniform, time_points, nn_intervals)

    # Mittelwert entfernen (Detrending)
    nn_interp -= nn_interp.mean()

    # Welch-Periodogramm
    try:
        freqs, psd = welch(nn_interp, fs=fs, nperseg=min(len(nn_interp), 64))
    except ValueError:
        return 1.0

    # LF und HF Power berechnen
    lf_mask = (freqs >= 0.04) & (freqs < 0.15)
    hf_mask = (freqs >= 0.15) & (freqs <= 0.40)

    lf_power = np.trapezoid(psd[lf_mask], freqs[lf_mask]) if lf_mask.any() else 0
    hf_power = np.trapezoid(psd[hf_mask], freqs[hf_mask]) if hf_mask.any() else 0

    if hf_power <= 0:
        return 2.0  # Kein HF-Signal → eher gestresst

    return float(lf_power / hf_power)


def _calculate_stress_score(rmssd: float, sdnn: float, lf_hf: float) -> int:
    """
    Berechnet einen Stress-Score von 0 (sehr entspannt) bis 100 (sehr gestresst).

    Die Gewichtung basiert auf publizierten Richtwerten für HRV-Metriken:
    - RMSSD: Hauptindikator (50% Gewichtung)
    - SDNN: Sekundärindikator (30% Gewichtung)
    - LF/HF: Ergänzender Indikator (20% Gewichtung)

    Die Score-Berechnung nutzt eine Sigmoid-ähnliche Transformation,
    damit extreme Werte nicht zu extremen Scores führen.
    """

    # RMSSD Score: 0 (entspannt, >60ms) bis 100 (gestresst, <10ms)
    # Sigmoid-Mapping: Mitte bei ~30ms
    rmssd_score = 100 * (1 / (1 + np.exp((rmssd - 30) / 10)))

    # SDNN Score: 0 (entspannt, >100ms) bis 100 (gestresst, <20ms)
    sdnn_score = 100 * (1 / (1 + np.exp((sdnn - 50) / 15)))

    # LF/HF Score: 0 (entspannt, <0.5) bis 100 (gestresst, >4.0)
    lf_hf_score = 100 * (1 / (1 + np.exp(-(lf_hf - 2.0) / 0.8)))

    # Gewichteter Gesamtscore
    stress = 0.50 * rmssd_score + 0.30 * sdnn_score + 0.20 * lf_hf_score

    return int(np.clip(round(stress), 0, 100))


def _stress_level_label(score: int) -> str:
    """Gibt das Stress-Level als Text zurück (für die Ampel-Darstellung)."""
    if score <= 33:
        return "niedrig"    # Grün
    elif score <= 66:
        return "mittel"     # Gelb
    else:
        return "hoch"       # Rot


def analyze_hrv(peak_indices: list[int], fps: float) -> HRVResult:
    """
    Hauptfunktion: Berechnet HRV-Metriken und Stress-Score aus Peak-Daten.

    Args:
        peak_indices: Frame-Indizes der erkannten Herzschläge
                      (aus rppg_engine.analyze_video()).
        fps: Framerate des Videos.

    Returns:
        HRVResult mit RMSSD, SDNN, LF/HF, Stress-Score und Level.

    Raises:
        ValueError: Wenn zu wenige Peaks vorhanden sind.

    Beispiel:
        >>> result = analyze_hrv(peak_indices=[0, 28, 57, 85, 114], fps=30.0)
        >>> print(f"Stress: {result.stress_score}/100 ({result.stress_level})")
    """
    # 1. NN-Intervalle berechnen
    nn_intervals = _compute_nn_intervals(peak_indices, fps)

    # 2. HRV-Metriken berechnen
    rmssd = _compute_rmssd(nn_intervals)
    sdnn = _compute_sdnn(nn_intervals)
    lf_hf = _compute_lf_hf_ratio(nn_intervals)

    # 3. Stress-Score
    stress_score = _calculate_stress_score(rmssd, sdnn, lf_hf)
    stress_level = _stress_level_label(stress_score)

    # 4. Mittlerer RR-Abstand
    mean_rr = float(nn_intervals.mean())

    return HRVResult(
        rmssd_ms=round(rmssd, 1),
        sdnn_ms=round(sdnn, 1),
        lf_hf_ratio=round(lf_hf, 2),
        stress_score=stress_score,
        stress_level=stress_level,
        mean_rr_ms=round(mean_rr, 1),
        nn_intervals=nn_intervals.tolist()
    )
