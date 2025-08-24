#!/usr/bin/env python3
"""
TikTok Scraper Launcher
Activates virtual environment and runs the application
"""

import os
import sys
import subprocess
from pathlib import Path

def main():
    """Main launcher function"""
    print("🚀 TikTok Scraper Launcher")
    print("=" * 40)
    
    # Check if we're in a virtual environment
    if hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("✅ Virtual environment is active")
    else:
        print("⚠️  Virtual environment not detected")
        print("Please activate the virtual environment first:")
        print("   venv\\Scripts\\activate")
        return
    
    # Check if required packages are installed
    try:
        import requests
        import PyQt6
        from apify_client import ApifyClient
        print("✅ All required packages are installed")
    except ImportError as e:
        print(f"❌ Missing package: {e}")
        print("Please install requirements: pip install -r requirements.txt")
        return
    
    # Run the main application
    try:
        print("🎵 Starting TikTok Scraper...")
        
        # Stelle sicher, dass wir die richtige Datei aus src verwenden
        src_path = os.path.join(os.path.dirname(__file__), 'src')
        if not os.path.exists(os.path.join(src_path, 'tiktok_scraper_complete.py')):
            print("❌ File 'src/tiktok_scraper_complete.py' not found!")
            return
            
        sys.path.insert(0, src_path)
        print("📁 Added 'src' to Python path")
        
        print("📦 Importing tiktok_scraper_complete...")
        from tiktok_scraper_complete import main as run_app
        print("✅ Successfully imported main function")
        
        print("🚀 Starting application...")
        run_app()
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Please check if the file 'src/tiktok_scraper_complete.py' exists")
        return
    except Exception as e:
        print(f"❌ Error starting application: {e}")
        import traceback
        traceback.print_exc()
        return

if __name__ == "__main__":
    main()
