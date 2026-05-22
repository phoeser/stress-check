"""
Pydantic-Modelle für die FastAPI-Endpoints.

Definiert die Request- und Response-Schemas für die API.
"""

from pydantic import BaseModel, Field


class AnalysisResponse(BaseModel):
    """Response-Schema für den /analyze Endpoint."""

    # Puls
    bpm: float = Field(..., description="Herzfrequenz in BPM", ge=30, le=220)
    confidence: float = Field(
        ..., description="Qualitätsschätzung der Pulsmessung (0–1)", ge=0, le=1
    )

    # HRV-Metriken
    rmssd_ms: float = Field(..., description="RMSSD in Millisekunden")
    sdnn_ms: float = Field(..., description="SDNN in Millisekunden")
    lf_hf_ratio: float = Field(..., description="LF/HF-Verhältnis")

    # Stress
    stress_score: int = Field(
        ..., description="Stress-Score 0 (entspannt) bis 100 (gestresst)",
        ge=0, le=100
    )
    stress_level: str = Field(
        ..., description="Stress-Level: niedrig/mittel/hoch"
    )

    # Signal-Daten (für Chart.js im Frontend)
    bvp_signal: list[float] = Field(
        ..., description="Normalisiertes BVP-Signal für die Visualisierung"
    )


class ErrorResponse(BaseModel):
    """Fehler-Response."""
    error: str = Field(..., description="Fehlermeldung")
    detail: str | None = Field(None, description="Technische Details")
