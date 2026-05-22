@echo off
title GitHub Push - Stress-Check
echo ============================================================
echo   Code zu GitHub hochladen
echo ============================================================
echo.
cd /d "%~dp0"
echo Ordner: %CD%
echo.

where git >nul 2>&1
if errorlevel 1 (
    echo FEHLER: Git ist NICHT installiert!
    echo Bitte installiere Git von: https://git-scm.com/download/win
    goto :ende
)

echo Git gefunden:
git --version
echo.

if not exist ".git" (
    echo Initialisiere Git...
    git init
)

git config user.email "phoeser@web.de"
git config user.name "Paul Hoeser"

echo [1/4] Dateien vorbereiten...
git add .

echo [2/4] Commit erstellen...
git commit -m "rPPG Stress-Check v1.0"

echo [3/4] Branch konfigurieren...
git branch -M main

git remote remove origin >nul 2>&1
git remote add origin https://github.com/phoeser/stress-check.git

echo [4/4] Push zu GitHub...
git push -u origin main

echo.
echo ============================================================
echo   FERTIG - siehe Ausgabe oben
echo ============================================================

:ende
echo.
echo Fenster bleibt offen. Zum Schliessen einfach X klicken.
cmd /k
