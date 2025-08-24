@echo off
echo 🚀 TikTok Scraper Launcher
echo ========================

REM Check if virtual environment exists
if not exist "venv\Scripts\activate.bat" (
    echo ❌ Virtual environment not found!
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo ❌ Failed to create virtual environment
        pause
        exit /b 1
    )
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Check if requirements are installed
echo Checking dependencies...
python -c "import requests, PyQt6, apify_client" 2>nul
if errorlevel 1 (
    echo Installing requirements...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ❌ Failed to install requirements
        pause
        exit /b 1
    )
)

REM Run the application
echo 🎵 Starting TikTok Scraper...
python src\tiktok_scraper_complete.py

REM Keep window open if there's an error
if errorlevel 1 (
    echo ❌ Application failed to start
    pause
)
