# Dockerfile für den rPPG Stress-Check
# Optimiert für Render.com Free Tier (512 MB RAM)

FROM python:3.11-slim

# System-Dependencies für OpenCV (headless)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Arbeitsverzeichnis
WORKDIR /app

# Dependencies zuerst (Docker-Cache nutzen)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App-Code kopieren
COPY backend/ backend/
COPY frontend/ frontend/

# Port (Render setzt PORT als Env-Variable)
EXPOSE 8000

# Server starten – Render setzt $PORT automatisch
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}
