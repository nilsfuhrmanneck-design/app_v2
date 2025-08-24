@echo off
REM TikTok Scraper - Test Runner für Windows
REM Führt alle Tests aus und erstellt Berichte

echo.
echo ========================================
echo    TikTok Scraper - Test Suite
echo ========================================
echo.

REM Prüfe ob Python verfügbar ist
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python ist nicht installiert oder nicht im PATH verfügbar!
    echo Bitte installieren Sie Python und stellen Sie sicher, dass es im PATH ist.
    pause
    exit /b 1
)

REM Prüfe ob virtuelle Umgebung aktiviert ist
if not defined VIRTUAL_ENV (
    echo WARNUNG: Keine virtuelle Umgebung aktiviert.
    echo Es wird empfohlen, eine virtuelle Umgebung zu verwenden.
    echo.
    set /p choice="Möchten Sie fortfahren? (j/n): "
    if /i not "%choice%"=="j" (
        echo Test-Ausführung abgebrochen.
        pause
        exit /b 0
    )
)

echo Starte Test-Ausführung...
echo.

REM Führe Tests aus
python run_tests.py

REM Prüfe Exit-Code
if errorlevel 1 (
    echo.
    echo ========================================
    echo    Tests fehlgeschlagen!
    echo ========================================
    echo.
    echo Überprüfen Sie die Fehler-Details oben.
    echo.
) else (
    echo.
    echo ========================================
    echo    Alle Tests erfolgreich!
    echo ========================================
    echo.
)

echo.
echo Test-Berichte wurden erstellt:
echo - JSON-Bericht: test_report_*.json
echo - HTML-Bericht: test_report_*.html
echo.

pause
