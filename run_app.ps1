# TikTok Scraper Launcher (PowerShell)
Write-Host "🚀 TikTok Scraper Launcher" -ForegroundColor Green
Write-Host "========================" -ForegroundColor Green

# Check if virtual environment exists
if (-not (Test-Path "venv\Scripts\Activate.ps1")) {
    Write-Host "❌ Virtual environment not found!" -ForegroundColor Red
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Failed to create virtual environment" -ForegroundColor Red
        Read-Host "Press Enter to continue"
        exit 1
    }
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& "venv\Scripts\Activate.ps1"

# Check if requirements are installed
Write-Host "Checking dependencies..." -ForegroundColor Yellow
try {
    python -c "import requests, PyQt6, apify_client" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Dependencies not found"
    }
    Write-Host "✅ All dependencies are installed" -ForegroundColor Green
} catch {
    Write-Host "Installing requirements..." -ForegroundColor Yellow
    pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ Failed to install requirements" -ForegroundColor Red
        Read-Host "Press Enter to continue"
        exit 1
    }
}

# Run the application
Write-Host "🎵 Starting TikTok Scraper..." -ForegroundColor Green
python src\tiktok_scraper_complete.py

# Keep window open if there's an error
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Application failed to start" -ForegroundColor Red
    Read-Host "Press Enter to continue"
}
