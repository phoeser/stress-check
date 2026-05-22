"""
FastAPI Backend fuer den rPPG Stress-Check.

Stellt den /analyze Endpoint bereit, der ein Video entgegennimmt,
per rPPG den Puls analysiert und HRV-basierte Stress-Werte zurueckgibt.

DSGVO: Videos werden nur in-memory verarbeitet und nie gespeichert.
"""

import tempfile
import os
import logging
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware

from backend.rppg_engine import analyze_video
from backend.hrv_analysis import analyze_hrv
from backend.schemas import AnalysisResponse, ErrorResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("stress-check")

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

MAX_VIDEO_SIZE = 50 * 1024 * 1024

app = FastAPI(
    title="rPPG Stress-Check",
    description="Puls- und Stressanalyse per Webcam-Video",
    version="0.2.0",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"{request.method} {request.url.path}")
    response = await call_next(request)
    return response


@app.get("/", response_class=HTMLResponse)
async def root():
    return FileResponse(FRONTEND_DIR / "consent.html")


@app.get("/app", response_class=HTMLResponse)
async def app_page():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": "0.2.0"}


@app.post(
    "/analyze",
    response_model=AnalysisResponse,
    responses={
        400: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
)
async def analyze(video: UploadFile = File(..., description="Webcam-Video (MP4/WebM)")):
    """Analysiert ein Webcam-Video und gibt Puls + Stress-Werte zurueck."""
    allowed_types = {"video/mp4", "video/webm", "video/avi", "video/x-matroska"}
    if video.content_type and video.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Ungueltiges Videoformat: {video.content_type}. Erlaubt: MP4, WebM, AVI, MKV."
        )

    tmp_path = None
    try:
        content = await video.read()

        if len(content) > MAX_VIDEO_SIZE:
            raise HTTPException(status_code=413, detail=f"Video zu gross ({len(content) / 1024 / 1024:.1f} MB). Maximum: 50 MB.")

        if len(content) < 1000:
            raise HTTPException(status_code=400, detail="Video-Datei ist zu klein oder leer.")

        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_file:
            tmp_path = tmp_file.name
            tmp_file.write(content)

        logger.info(f"Video empfangen: {len(content) / 1024:.0f} KB, Typ: {video.content_type}")

        rppg_result = analyze_video(tmp_path)
        logger.info(f"rPPG: {rppg_result.bpm} BPM, Confidence: {rppg_result.confidence:.0%}")

        hrv_result = analyze_hrv(peak_indices=rppg_result.peak_indices, fps=rppg_result.fps)
        logger.info(f"HRV: Stress {hrv_result.stress_score}/100 ({hrv_result.stress_level})")

        return AnalysisResponse(
            bpm=rppg_result.bpm,
            confidence=rppg_result.confidence,
            rmssd_ms=hrv_result.rmssd_ms,
            sdnn_ms=hrv_result.sdnn_ms,
            lf_hf_ratio=hrv_result.lf_hf_ratio,
            stress_score=hrv_result.stress_score,
            stress_level=hrv_result.stress_level,
            bvp_signal=rppg_result.bvp_signal,
        )

    except HTTPException:
        raise
    except ValueError as e:
        logger.warning(f"Analyse-Fehler (Eingabe): {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Analyse-Fehler (intern): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Analyse fehlgeschlagen: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)
            logger.info("Temporaere Videodatei geloescht")


app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
