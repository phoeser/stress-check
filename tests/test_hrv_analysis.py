"""
Tests für die HRV-Analyse und Stress-Score-Berechnung.
"""

import numpy as np
import pytest
from backend.hrv_analysis import (
    analyze_hrv,
    _compute_nn_intervals,
    _compute_rmssd,
    _compute_sdnn,
    _calculate_stress_score,
    _stress_level_label,
)


class TestNNIntervals:
    """Tests für die NN-Intervall-Berechnung."""

    def test_basic_calculation(self):
        """NN-Intervalle sollten korrekt aus Peaks berechnet werden."""
        fps = 30.0
        # Peaks alle 25 Frames = 833ms bei 30 FPS → ~72 BPM
        peaks = [0, 25, 50, 75, 100, 125, 150]
        nn = _compute_nn_intervals(peaks, fps)
        expected_ms = 25 / fps * 1000  # ~833 ms
        np.testing.assert_allclose(nn, expected_ms, atol=1.0)

    def test_rejects_too_few_peaks(self):
        """Bei weniger als 3 Peaks sollte ein Fehler kommen."""
        with pytest.raises(ValueError, match="Zu wenige"):
            _compute_nn_intervals([0, 25], fps=30.0)

    def test_filters_artifacts(self):
        """Extreme Intervalle (< 300ms oder > 1500ms) werden gefiltert."""
        fps = 30.0
        # Normaler Peak + ein Ausreißer (zu kurz)
        peaks = [0, 25, 50, 52, 75, 100]  # 52-50 = 2 Frames = 67ms → gefiltert
        nn = _compute_nn_intervals(peaks, fps)
        # Das 67ms-Intervall sollte rausgefiltert sein
        assert all(nn >= 300)


class TestHRVMetrics:
    """Tests für RMSSD und SDNN."""

    def test_rmssd_constant_intervals(self):
        """Bei konstanten Intervallen sollte RMSSD ≈ 0 sein."""
        nn = np.array([800.0, 800.0, 800.0, 800.0, 800.0])
        rmssd = _compute_rmssd(nn)
        assert rmssd < 1.0

    def test_rmssd_variable_intervals(self):
        """Bei variablen Intervallen sollte RMSSD > 0 sein."""
        nn = np.array([750.0, 850.0, 720.0, 880.0, 760.0])
        rmssd = _compute_rmssd(nn)
        assert rmssd > 10.0

    def test_sdnn_constant_intervals(self):
        """Bei konstanten Intervallen sollte SDNN ≈ 0 sein."""
        nn = np.array([800.0, 800.0, 800.0, 800.0, 800.0])
        sdnn = _compute_sdnn(nn)
        assert sdnn < 1.0


class TestStressScore:
    """Tests für die Stress-Score-Berechnung."""

    def test_relaxed_state(self):
        """Hohe HRV-Werte → niedriger Stress."""
        score = _calculate_stress_score(rmssd=60, sdnn=100, lf_hf=0.5)
        assert score <= 33, f"Erwartete niedriger Stress, bekam {score}"

    def test_stressed_state(self):
        """Niedrige HRV-Werte → hoher Stress."""
        score = _calculate_stress_score(rmssd=10, sdnn=20, lf_hf=4.0)
        assert score >= 60, f"Erwartete hoher Stress, bekam {score}"

    def test_score_range(self):
        """Score muss immer zwischen 0 und 100 liegen."""
        for _ in range(100):
            rmssd = np.random.uniform(5, 100)
            sdnn = np.random.uniform(10, 200)
            lf_hf = np.random.uniform(0.1, 10)
            score = _calculate_stress_score(rmssd, sdnn, lf_hf)
            assert 0 <= score <= 100

    def test_stress_levels(self):
        """Labels sollten korrekt zugeordnet werden."""
        assert _stress_level_label(0) == "niedrig"
        assert _stress_level_label(33) == "niedrig"
        assert _stress_level_label(34) == "mittel"
        assert _stress_level_label(66) == "mittel"
        assert _stress_level_label(67) == "hoch"
        assert _stress_level_label(100) == "hoch"


class TestAnalyzeHRV:
    """Integration-Tests für die Hauptfunktion."""

    def test_full_pipeline(self):
        """Komplette HRV-Analyse mit simulierten Peaks."""
        fps = 30.0
        # 15 Herzschläge bei ~72 BPM mit leichter Variation
        np.random.seed(42)
        rr_frames = fps * 60 / 72  # ~25 Frames pro Beat
        peaks = []
        pos = 0
        for _ in range(15):
            pos += rr_frames + np.random.normal(0, 1.5)
            peaks.append(int(pos))

        result = analyze_hrv(peaks, fps)

        assert result.rmssd_ms > 0
        assert result.sdnn_ms > 0
        assert result.lf_hf_ratio >= 0
        assert 0 <= result.stress_score <= 100
        assert result.stress_level in ("niedrig", "mittel", "hoch")
        assert result.mean_rr_ms > 300
        assert len(result.nn_intervals) > 0
