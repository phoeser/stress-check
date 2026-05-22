/**
 * Stress-Check Frontend – Webcam-Capture und Ergebnis-Darstellung.
 *
 * Ablauf:
 * 1. Einwilligung prüfen → ggf. auf Consent-Seite weiterleiten
 * 2. Webcam starten
 * 3. 30 Sekunden aufnehmen (MediaRecorder API)
 * 4. Video an /analyze senden
 * 5. Ergebnis darstellen (Stress-Ampel, BPM, HRV, Chart)
 */

// === Einwilligung prüfen ===
if (sessionStorage.getItem('consent') !== 'true') {
    window.location.href = '/';
}

// === DOM-Elemente ===
const webcamEl = document.getElementById('webcam');
const startBtn = document.getElementById('start-btn');
const stopBtn = document.getElementById('stop-btn');
const countdownEl = document.getElementById('countdown');
const progressBar = document.getElementById('progress-bar');
const progressFill = document.getElementById('progress-fill');
const statusSection = document.getElementById('status-section');
const statusText = document.getElementById('status-text');
const resultSection = document.getElementById('result-section');
const cameraSection = document.getElementById('camera-section');
const retryBtn = document.getElementById('retry-btn');
const errorSection = document.getElementById('error-section');
const errorText = document.getElementById('error-text');
const errorRetryBtn = document.getElementById('error-retry-btn');

// Ergebnis-Elemente
const stressScore = document.getElementById('stress-score');
const stressIndicator = document.getElementById('stress-indicator');
const stressLabel = document.getElementById('stress-label');
const bpmValue = document.getElementById('bpm-value');
const confidenceEl = document.getElementById('confidence');
const rmssdValue = document.getElementById('rmssd-value');
const sdnnValue = document.getElementById('sdnn-value');
const lfhfValue = document.getElementById('lfhf-value');

// === State ===
let mediaRecorder = null;
let recordedChunks = [];
let stream = null;
let bvpChart = null;
let recordingTimer = null;

const RECORD_DURATION = 30; // Sekunden

// === Webcam starten ===
async function initCamera() {
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            video: {
                width: { ideal: 640 },
                height: { ideal: 480 },
                frameRate: { ideal: 30 }
            },
            audio: false
        });
        webcamEl.srcObject = stream;
        startBtn.disabled = false;
    } catch (err) {
        showError(
            'Kamera konnte nicht gestartet werden. ' +
            'Bitte erlaube den Kamerazugriff in deinem Browser und lade die Seite neu.'
        );
        console.error('Kamera-Fehler:', err);
    }
}

// === Aufnahme starten ===
function startRecording() {
    recordedChunks = [];

    // MediaRecorder konfigurieren
    const mimeTypes = [
        'video/webm;codecs=vp9',
        'video/webm;codecs=vp8',
        'video/webm',
        'video/mp4',
    ];

    let selectedMime = '';
    for (const mime of mimeTypes) {
        if (MediaRecorder.isTypeSupported(mime)) {
            selectedMime = mime;
            break;
        }
    }

    if (!selectedMime) {
        showError('Dein Browser unterstützt keine Video-Aufnahme. Bitte verwende Chrome oder Firefox.');
        return;
    }

    mediaRecorder = new MediaRecorder(stream, { mimeType: selectedMime });

    mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
            recordedChunks.push(event.data);
        }
    };

    mediaRecorder.onstop = () => {
        const blob = new Blob(recordedChunks, { type: selectedMime });
        console.log(`Video aufgenommen: ${(blob.size / 1024).toFixed(0)} KB, Typ: ${selectedMime}`);
        uploadAndAnalyze(blob);
    };

    // UI aktualisieren
    startBtn.classList.add('hidden');
    stopBtn.classList.remove('hidden');
    progressBar.classList.remove('hidden');
    hideError();

    // Aufnahme starten
    mediaRecorder.start(1000); // Daten alle 1 Sekunde

    // Countdown & Progress
    let elapsed = 0;
    recordingTimer = setInterval(() => {
        elapsed++;
        const remaining = RECORD_DURATION - elapsed;
        progressFill.style.width = `${(elapsed / RECORD_DURATION) * 100}%`;

        if (remaining <= 5 && remaining > 0) {
            countdownEl.textContent = remaining;
            countdownEl.classList.remove('hidden');
        }

        if (elapsed >= RECORD_DURATION) {
            clearInterval(recordingTimer);
            recordingTimer = null;
            stopRecording();
        }
    }, 1000);

    // Abbrechen-Button
    stopBtn.onclick = () => {
        if (recordingTimer) {
            clearInterval(recordingTimer);
            recordingTimer = null;
        }
        // Nur abbrechen wenn weniger als 5 Sekunden aufgenommen
        if (elapsed < 5) {
            if (mediaRecorder && mediaRecorder.state !== 'inactive') {
                mediaRecorder.onstop = null; // Nicht analysieren
                mediaRecorder.stop();
            }
            resetToCamera();
            return;
        }
        stopRecording();
    };
}

function stopRecording() {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        mediaRecorder.stop();
    }
    countdownEl.classList.add('hidden');
    stopBtn.classList.add('hidden');
    progressBar.classList.add('hidden');
    progressFill.style.width = '0%';
}

// === Video hochladen und analysieren ===
async function uploadAndAnalyze(blob) {
    // UI: Analyse-Status zeigen
    cameraSection.classList.add('hidden');
    statusSection.classList.remove('hidden');
    statusText.textContent = 'Video wird hochgeladen und analysiert...';

    const formData = new FormData();
    formData.append('video', blob, 'recording.webm');

    try {
        const response = await fetch('/analyze', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            let errorMsg = 'Analyse fehlgeschlagen';
            try {
                const error = await response.json();
                errorMsg = error.detail || errorMsg;
            } catch (e) {
                errorMsg = `Server-Fehler (${response.status})`;
            }
            throw new Error(errorMsg);
        }

        const data = await response.json();
        showResults(data);

    } catch (err) {
        statusSection.classList.add('hidden');
        showError(err.message);
        cameraSection.classList.remove('hidden');
        startBtn.classList.remove('hidden');
    }
}

// === Ergebnisse darstellen ===
function showResults(data) {
    statusSection.classList.add('hidden');
    resultSection.classList.remove('hidden');

    // Stress-Ampel
    stressScore.textContent = data.stress_score;
    stressIndicator.className = 'stress-indicator';

    if (data.stress_level === 'niedrig') {
        stressIndicator.classList.add('low');
        stressLabel.textContent = 'Niedriger Stress';
    } else if (data.stress_level === 'mittel') {
        stressIndicator.classList.add('medium');
        stressLabel.textContent = 'Mittlerer Stress';
    } else {
        stressIndicator.classList.add('high');
        stressLabel.textContent = 'Hoher Stress';
    }

    // Messwerte
    bpmValue.textContent = Math.round(data.bpm);
    confidenceEl.textContent = `Confidence: ${Math.round(data.confidence * 100)}%`;
    rmssdValue.textContent = data.rmssd_ms.toFixed(1);
    sdnnValue.textContent = data.sdnn_ms.toFixed(1);
    lfhfValue.textContent = data.lf_hf_ratio.toFixed(2);

    // BVP-Chart
    renderBVPChart(data.bvp_signal);
}

// === BVP-Signal Chart ===
function renderBVPChart(signal) {
    const ctx = document.getElementById('bvp-chart').getContext('2d');

    if (bvpChart) {
        bvpChart.destroy();
    }

    const labels = signal.map((_, i) => i);

    bvpChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'BVP Signal',
                data: signal,
                borderColor: '#5b7a5e',
                borderWidth: 1.5,
                fill: false,
                pointRadius: 0,
                tension: 0.3
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: { display: false },
                y: { display: false }
            },
            animation: { duration: 1000 }
        }
    });
}

// === Fehler-Anzeige ===
function showError(message) {
    errorSection.classList.remove('hidden');
    errorText.textContent = message;
}

function hideError() {
    errorSection.classList.add('hidden');
}

// === Zurücksetzen ===
function resetToCamera() {
    resultSection.classList.add('hidden');
    statusSection.classList.add('hidden');
    hideError();
    cameraSection.classList.remove('hidden');
    startBtn.classList.remove('hidden');
    stopBtn.classList.add('hidden');
    progressBar.classList.add('hidden');
    countdownEl.classList.add('hidden');
    progressFill.style.width = '0%';
}

// === Event Listeners ===
startBtn.addEventListener('click', startRecording);
retryBtn.addEventListener('click', resetToCamera);
errorRetryBtn.addEventListener('click', () => {
    hideError();
    resetToCamera();
});

// === Init ===
startBtn.disabled = true;
initCamera();
