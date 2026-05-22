"""
rPPG Engine – Pulsextraktion aus Video mittels POS-Algorithmus.

Der POS-Algorithmus (Plane-Orthogonal-to-Skin) von Wang et al. (2017)
extrahiert das Blutvolumenpuls-Signal (BVP) aus den RGB-Farbkanälen
eines Gesichtsvideos. Daraus wird die Herzfrequenz (BPM) berechnet.

Referenz: Wang, W., den Brinker, A.C., Stuijk, S., de Haan, G. (2017).
"Algorithmic Principles of Remote PPG." IEEE TBME.
"""

import numpy as np
import cv2
from scipy.signal import butter, filtfilt, find_peaks
from dataclasses import dataclass


@dataclass
class RPPGResult:
    """Ergebnis der rPPG-Analyse."""
    bpm: float                    # Herzfrequenz in Schlägen pro Minute
    bvp_signal: list[float]       # Blood Volume Pulse Signal (normalisiert)
    peak_indices: list[int]       # Positionen der erkannten Herzschläge
    fps: float                    # Framerate des Videos
    confidence: float             # Qualitätsschätzung (0.0 – 1.0)


def _detect_face_roi(frame: np.ndarray) -> tuple[int, int, int, int] | None:
    """
    Erkennt ein Gesicht im Frame und gibt die ROI (Region of Interest) zurück.

    Nutzt den Haar-Cascade-Klassifikator von OpenCV. In Phase 1 können wir
    das durch MediaPipe Face Mesh ersetzen, falls nötig.

    Returns:
        (x, y, w, h) oder None, wenn kein Gesicht erkannt wurde.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(cascade_path)

    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(80, 80)
    )

    if len(faces) == 0:
        return None

    # Größtes Gesicht nehmen (am nächsten zur Kamera)
    faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
    x, y, w, h = faces[0]

    # ROI auf Stirn + Wangen einschränken (weniger Bewegungsartefakte)
    # Obere 60% des Gesichts, mittlere 80% der Breite
    roi_x = x + int(w * 0.1)
    roi_y = y + int(h * 0.05)
    roi_w = int(w * 0.8)
    roi_h = int(h * 0.6)

    return (roi_x, roi_y, roi_w, roi_h)


def _extract_rgb_signals(video_path: str) -> tuple[np.ndarray, float]:
    """
    Liest ein Video ein und extrahiert die mittleren RGB-Werte der Gesichts-ROI
    pro Frame.

    Returns:
        (rgb_signals, fps) – rgb_signals hat Shape (N, 3) für N Frames.

    Raises:
        ValueError: Wenn das Video nicht gelesen werden kann oder kein Gesicht
                    in genügend Frames erkannt wird.
    """
    cap = cv2.VideoCapture(video_path)

    if not cap.isOpened():
        raise ValueError(f"Video konnte nicht geöffnet werden: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        fps = 30.0  # Fallback für Webcam-Videos ohne FPS-Metadaten

    rgb_means = []
    frames_without_face = 0
    last_roi = None

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Gesichtserkennung (nicht jeden Frame – Performance)
        if last_roi is None or len(rgb_means) % 10 == 0:
            roi = _detect_face_roi(frame)
            if roi is not None:
                last_roi = roi
                frames_without_face = 0
            else:
                frames_without_face += 1

        if last_roi is None:
            continue

        x, y, w, h = last_roi
        roi_frame = frame[y:y+h, x:x+w]

        if roi_frame.size == 0:
            continue

        # Mittlere RGB-Werte der ROI
        mean_rgb = roi_frame.mean(axis=(0, 1))  # BGR in OpenCV
        rgb_means.append([mean_rgb[2], mean_rgb[1], mean_rgb[0]])  # → RGB

    cap.release()

    if len(rgb_means) < 30:
        raise ValueError(
            f"Zu wenige Frames mit erkanntem Gesicht: {len(rgb_means)}. "
            "Mindestens 30 Frames (ca. 1 Sekunde) werden benötigt."
        )

    return np.array(rgb_means), fps


def _pos_algorithm(rgb_signals: np.ndarray, fps: float, window_size: float = 1.6) -> np.ndarray:
    """
    POS-Algorithmus (Plane-Orthogonal-to-Skin).

    Projiziert die RGB-Signale auf eine Ebene orthogonal zur Hautfarbe,
    um das Pulssignal von Beleuchtungsänderungen zu trennen.

    Args:
        rgb_signals: Array mit Shape (N, 3), mittlere RGB-Werte pro Frame.
        fps: Framerate des Videos.
        window_size: Fenstergröße in Sekunden (Default: 1.6s wie im Paper).

    Returns:
        BVP-Signal (Blood Volume Pulse) als 1D-Array.
    """
    n_frames = rgb_signals.shape[0]
    window_len = int(window_size * fps)

    # Sicherstellen, dass Fenster nicht größer als Signal
    window_len = min(window_len, n_frames)

    bvp = np.zeros(n_frames)

    for t in range(window_len - 1, n_frames):
        # Zeitfenster extrahieren
        start = t - window_len + 1
        window = rgb_signals[start:t+1, :]

        # Normalisierung: Teile durch den Mittelwert jedes Kanals
        mean_rgb = window.mean(axis=0)
        if np.any(mean_rgb == 0):
            continue
        normalized = window / mean_rgb

        # POS-Projektion
        # S1 = Xn - Yn, S2 = Xn + Yn - 2*Zn
        # (Xn, Yn, Zn = normalisierte R, G, B)
        s1 = normalized[:, 0] - normalized[:, 1]  # R - G
        s2 = normalized[:, 0] + normalized[:, 1] - 2 * normalized[:, 2]  # R + G - 2B

        # Alpha = std(S1) / std(S2)
        std_s1 = np.std(s1)
        std_s2 = np.std(s2)

        if std_s2 == 0:
            continue

        alpha = std_s1 / std_s2

        # Pulse signal = S1 + alpha * S2
        pulse = s1 + alpha * s2

        # Zum BVP-Signal addieren (überlappende Fenster)
        bvp[start:t+1] += (pulse - pulse.mean())

    return bvp


def _bandpass_filter(signal: np.ndarray, fps: float,
                     low_hz: float = 0.7, high_hz: float = 3.5) -> np.ndarray:
    """
    Bandpass-Filter für das BVP-Signal.

    Lässt nur Frequenzen zwischen 0.7 Hz (42 BPM) und 3.5 Hz (210 BPM) durch.
    Das entspricht dem physiologisch sinnvollen Pulsbereich.
    """
    nyquist = fps / 2

    # Sicherstellen, dass Frequenzen unter Nyquist liegen
    low = max(low_hz / nyquist, 0.01)
    high = min(high_hz / nyquist, 0.99)

    b, a = butter(N=3, Wn=[low, high], btype='bandpass')
    filtered = filtfilt(b, a, signal)

    return filtered


def _estimate_bpm(signal: np.ndarray, fps: float) -> tuple[float, float]:
    """
    Schätzt die Herzfrequenz (BPM) über FFT (Frequenzanalyse).

    Returns:
        (bpm, confidence) – BPM-Wert und Qualitätsschätzung (0–1).
    """
    n = len(signal)

    # FFT berechnen
    fft_vals = np.fft.rfft(signal)
    fft_freqs = np.fft.rfftfreq(n, d=1.0/fps)

    # Power Spectrum
    power = np.abs(fft_vals) ** 2

    # Nur physiologisch sinnvolle Frequenzen: 0.7–3.5 Hz (42–210 BPM)
    valid_mask = (fft_freqs >= 0.7) & (fft_freqs <= 3.5)
    valid_power = power.copy()
    valid_power[~valid_mask] = 0

    # Dominante Frequenz finden
    peak_idx = np.argmax(valid_power)
    peak_freq = fft_freqs[peak_idx]
    bpm = peak_freq * 60.0

    # Confidence: Wie dominant ist der Peak im Vergleich zum Rest?
    if valid_power.sum() > 0:
        confidence = float(valid_power[peak_idx] / valid_power.sum())
    else:
        confidence = 0.0

    # Confidence auf 0–1 normalisieren (typisch 0.1–0.5 ist schon gut)
    confidence = min(confidence * 3, 1.0)

    return bpm, confidence


def analyze_video(video_path: str) -> RPPGResult:
    """
    Hauptfunktion: Analysiert ein Video und gibt Puls + BVP-Signal zurück.

    Das ist die zentrale API dieser Engine. Sie nimmt einen Videopfad entgegen
    und liefert BPM, das BVP-Signal und die erkannten Peaks.

    Args:
        video_path: Pfad zum Videodatei (MP4, WebM, AVI).

    Returns:
        RPPGResult mit BPM, BVP-Signal, Peaks, FPS und Confidence.

    Raises:
        ValueError: Wenn das Video nicht verarbeitet werden kann.

    Beispiel:
        >>> result = analyze_video("test_video.mp4")
        >>> print(f"Puls: {result.bpm:.0f} BPM (Confidence: {result.confidence:.0%})")
    """
    # 1. RGB-Signale aus dem Video extrahieren
    rgb_signals, fps = _extract_rgb_signals(video_path)

    # 2. POS-Algorithmus anwenden → BVP-Signal
    bvp_raw = _pos_algorithm(rgb_signals, fps)

    # 3. Bandpass-Filter (42–210 BPM)
    bvp_filtered = _bandpass_filter(bvp_raw, fps)

    # 4. BPM schätzen via FFT
    bpm, confidence = _estimate_bpm(bvp_filtered, fps)

    # 5. Peaks (Herzschläge) im Signal finden
    # Mindestabstand zwischen Peaks: 0.4 Sekunden (= max 150 BPM)
    min_distance = int(fps * 0.4)
    peaks, _ = find_peaks(bvp_filtered, distance=min_distance)

    # 6. Signal normalisieren für die Ausgabe
    bvp_norm = bvp_filtered / (np.max(np.abs(bvp_filtered)) + 1e-8)

    return RPPGResult(
        bpm=round(bpm, 1),
        bvp_signal=bvp_norm.tolist(),
        peak_indices=peaks.tolist(),
        fps=fps,
        confidence=round(confidence, 3)
    )
