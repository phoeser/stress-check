# rPPG Stress-Check Tool

Browserbasiertes Wellness-Tool zur Puls- und Stressmessung per Webcam-Video.

## Was macht dieses Tool?

1. **Webcam-Aufnahme** (30 Sekunden) im Browser
2. **rPPG-Analyse** per POS-Algorithmus (Plane-Orthogonal-to-Skin) – extrahiert den Puls aus Farbveränderungen der Haut
3. **HRV-Berechnung** (RMSSD, SDNN, LF/HF-Ratio)
4. **Stress-Score** (0–100) mit Ampel-Darstellung (grün/gelb/rot)

## Tech-Stack

- **Backend:** Python 3.11+, FastAPI
- **rPPG:** POS-Algorithmus (CPU-basiert, kein GPU nötig)
- **HRV:** neurokit2
- **Frontend:** Vanilla HTML/JS/CSS, Chart.js
- **Deployment:** Docker, Nginx, Hetzner Cloud (EU)

## Schnellstart

```bash
# 1. Repository klonen
git clone https://github.com/DEIN-USER/rppg-stress-check.git
cd rppg-stress-check

# 2. Virtuelle Umgebung erstellen
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 3. Dependencies installieren
pip install -r requirements.txt

# 4. Demo-Test ausführen
python demo_test.py

# 5. Server starten
uvicorn backend.main:app --reload
```

## Projektstruktur

```
rppg-stress-check/
├── README.md
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── demo_test.py             # Phase-0-Test: rPPG-Pipeline verifizieren
├── backend/
│   ├── main.py              # FastAPI App
│   ├── rppg_engine.py       # POS-Algorithmus
│   ├── hrv_analysis.py      # HRV + Stress-Score
│   └── schemas.py           # Pydantic-Modelle
├── frontend/
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── consent.html
└── tests/
    ├── test_rppg_engine.py
    └── test_hrv_analysis.py
```

## DSGVO-Hinweise

- Kein Video wird auf dem Server gespeichert – nur In-Memory-Verarbeitung
- Einwilligungsscreen vor jeder Kamerafreigabe
- Hosting ausschließlich in der EU (Hetzner, Deutschland)
- Kein Tracking, keine Cookies, kein Analytics

## Lizenz

Internes Tool – nicht zur Weitergabe bestimmt.
