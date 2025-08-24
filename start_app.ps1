# TikTok Scraper Starter
Write-Host "🚀 TikTok Scraper Starter" -ForegroundColor Green
Write-Host "========================" -ForegroundColor Green

# Aktiviere Virtual Environment
& ".\venv\Scripts\Activate.ps1"

# Prüfe und installiere fehlende Abhängigkeiten
Write-Host "📦 Prüfe Abhängigkeiten..." -ForegroundColor Yellow
pip install -r requirements.txt --quiet

# Starte die Anwendung
Write-Host "🎵 Starte Anwendung..." -ForegroundColor Green
python run_app.py

# Pause am Ende
Read-Host "Drücke Enter zum Beenden"
