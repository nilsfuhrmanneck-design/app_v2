@echo off
echo 🚀 TikTok Scraper Starter
echo ========================

REM Aktiviere Virtual Environment
call venv\Scripts\activate.bat

REM Prüfe und installiere fehlende Abhängigkeiten
echo 📦 Prüfe Abhängigkeiten...
pip install -r requirements.txt --quiet

REM Starte die Anwendung
echo 🎵 Starte Anwendung...
python run_app.py

REM Pause am Ende
pause
