@echo off
echo ============================================================
echo   rPPG Stress-Check – Setup und Start
echo ============================================================
echo.

:: Pruefen ob Python installiert ist
python --version >nul 2>&1
if errorlevel 1 (
    echo FEHLER: Python ist nicht installiert oder nicht im PATH.
    echo Bitte installiere Python 3.11+ von https://python.org
    pause
    exit /b 1
)

:: Virtuelle Umgebung erstellen (falls noch nicht vorhanden)
if not exist "venv" (
    echo [1/3] Erstelle virtuelle Umgebung...
    python -m venv venv
    if errorlevel 1 (
        echo FEHLER: Konnte virtuelle Umgebung nicht erstellen.
        pause
        exit /b 1
    )
    echo       Virtuelle Umgebung erstellt.
) else (
    echo [1/3] Virtuelle Umgebung existiert bereits.
)

:: Aktivieren und Dependencies installieren
echo [2/3] Installiere Dependencies...
call venv\Scripts\activate
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo FEHLER: Dependencies konnten nicht installiert werden.
    pause
    exit /b 1
)
echo       Dependencies installiert.

:: Server starten
echo [3/3] Starte Server...
echo.
echo ============================================================
echo   Server laeuft auf: http://localhost:8000
echo   Oeffne diese URL in deinem Browser (Chrome empfohlen).
echo   Zum Stoppen: Strg+C
echo ============================================================
echo.
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
