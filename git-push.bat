@echo off
title Code zu GitHub hochladen
echo ============================================================
echo   Code zu GitHub hochladen
echo ============================================================
echo.

cd /d "%~dp0"
echo Ordner: %CD%
echo.

:: Pruefen ob Git installiert ist
where git >nul 2>&1
if errorlevel 1 (
    echo FEHLER: Git ist nicht installiert!
    echo.
    echo Bitte installiere Git von: https://git-scm.com/download/win
    echo Waehle bei der Installation alle Standard-Optionen.
    echo Starte danach dieses Script erneut.
    echo.
    pause
    exit /b 1
)

echo Git gefunden:
git --version
echo.

:: Git-Repo pruefen/initialisieren
if not exist ".git" (
    echo Initialisiere Git-Repository...
    git init
)

:: Git-Config pruefen
git config user.email >nul 2>&1
if errorlevel 1 (
    echo Setze Git-Konfiguration...
    git config user.email "phoeser@web.de"
    git config user.name "Paul Hoeser"
)

:: Alle Dateien hinzufuegen
echo [1/4] Dateien werden vorbereitet...
git add .
echo.

:: Commit erstellen
echo [2/4] Commit wird erstellt...
git commit -m "rPPG Stress-Check: Puls- und Stressmessung per Webcam"
echo.

:: Branch auf main setzen
echo [3/4] Branch wird konfiguriert...
git branch -M main
echo.

:: Remote hinzufuegen
git remote remove origin >nul 2>&1
git remote add origin https://github.com/phoeser/stress-check.git

:: Pushen
echo [4/4] Code wird zu GitHub hochgeladen...
echo (Es oeffnet sich moeglicherweise ein Browser-Fenster zur Anmeldung)
echo.
git push -u origin main

echo.
echo ============================================================
if errorlevel 1 (
    echo   Push fehlgeschlagen - siehe Meldung oben.
) else (
    echo   FERTIG! Code ist auf GitHub:
    echo   https://github.com/phoeser/stress-check
)
echo ============================================================
echo.
echo Druecke eine beliebige Taste zum Schliessen...
pause >nul
