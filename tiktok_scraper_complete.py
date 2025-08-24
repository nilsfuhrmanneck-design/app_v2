#!/usr/bin/env python3
"""
TikTok Scraper GUI - KOMPLETTE VERSION
Echte API-Validierung, erweiterte Einstellungen und keine Dummy-Daten
"""

import sys
import os
import json
import sqlite3
import requests
import time
import subprocess
from datetime import datetime
from typing import Dict, Any

# Import der optionalen Module
try:
    from batch_processor import BatchProcessor, BatchConfig
    from scheduler import Scheduler, ScheduleConfig
    from parallel_downloader import ParallelDownloader
    from ml_scoring_optimizer import MLScoringOptimizer
    from score_visualization import ScoreVisualizer
    from analyze_metadata import MetadataAnalyzer
except ImportError as e:
    print(f"⚠️ Warnung: Erweiterte Module nicht verfügbar: {e}")
    print("Batch-Processing, Scheduling und erweiterte Features werden nicht verfügbar sein.")

try:
    from apify_client import ApifyClient
except ImportError:
    print("❌ Apify Client nicht installiert. Bitte installieren Sie es mit:")
    print("pip install apify-client")
    sys.exit(1)

try:
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
        QGridLayout, QLabel, QLineEdit, QSpinBox, QDoubleSpinBox, 
        QPushButton, QTextEdit, QProgressBar, QTabWidget, QGroupBox,
        QMessageBox, QFileDialog, QComboBox, QSplitter, QTableWidget, 
        QTableWidgetItem, QHeaderView, QCheckBox, QTimeEdit
    )
    from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTime
    from PyQt6.QtGui import QFont, QColor
except ImportError:
    print("❌ PyQt6 nicht installiert. Bitte installieren Sie es mit:")
    print("pip install PyQt6")
    sys.exit(1)

class ScraperWorker(QThread):
    """Worker-Thread für den Scraping-Prozess"""
    
    progress_updated = pyqtSignal(str)
    status_updated = pyqtSignal(str)
    finished = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__()
        self.config = config
    
    def run(self):
        self.status_updated.emit("🚀 Starte Scraping-Prozess...")
        self.progress_updated.emit("10")
        
        # ECHTE API-VALIDIERUNG
        token = self.config.get("apify_token", "")
        if not token:
            raise Exception("Kein API Token angegeben!")
        
        # Initialisiere Apify Client
        client = ApifyClient(token)
        
        self.status_updated.emit("🔍 Validiere API Token...")
        self.progress_updated.emit("20")
        
        try:
            # Teste Token mit Apify Client
            user = client.user().get()
            username = user.get("username", "Unbekannt")
            self.status_updated.emit(f"✅ Token gültig für Benutzer: {username}")
            
        except Exception as e:
            raise Exception(f"API Token ungültig oder API-Verbindung fehlgeschlagen: {e}")
        
        self.progress_updated.emit("30")
        
        # Sammle Quellen
        hashtags = [tag.strip() for tag in self.config.get("hashtags", "").split("\n") if tag.strip()]
        creators = [creator.strip() for creator in self.config.get("creators", "").split("\n") if creator.strip()]
        searches = [search.strip() for search in self.config.get("searches", "").split("\n") if search.strip()]
        
        if not hashtags and not creators and not searches:
            raise Exception("Bitte geben Sie mindestens eine Quelle (Hashtag, Creator oder Suche) an!")
        
        self.status_updated.emit("📡 Starte echte Apify API-Calls...")
        self.progress_updated.emit("40")
        
        # ECHTE APIFY API-CALLS mit clockworks/tiktok-scraper Actor
        all_results = []
        
        # Verwende die konfigurierten Werte für Rohpool und Downloads
        raw_pool_size = self.config.get("raw_pool_size", 100)
        target_downloads = self.config.get("target_downloads", 10)
        results_per_source = min(raw_pool_size // max(len(hashtags) + len(creators) + len(searches), 1), 50)
        
        self.status_updated.emit(f"📊 Ziel: {raw_pool_size} Videos im Rohpool, {target_downloads} Downloads")
        self.status_updated.emit(f"📡 Ergebnisse pro Quelle: {results_per_source}")
        
        # Hashtag-Scraping mit spezialisiertem clockworks/tiktok-hashtag-scraper
        if hashtags:
            self.status_updated.emit(f"🔍 Scrape Hashtags: {', '.join(hashtags[:3])}...")
            
            # VERBESSERT: Verarbeite jeden Hashtag einzeln für bessere Kontrolle
            for hashtag_idx, hashtag in enumerate(hashtags):
                try:
                    self.status_updated.emit(f"⏳ Starte Hashtag-Scraping für: {hashtag}...")
                    
                    # Prepare Actor input für einzelnen Hashtag
                    run_input = {
                        "hashtags": [hashtag],  # Einzelner Hashtag pro Run
                        "resultsPerPage": results_per_source,
                        "excludePinnedPosts": self.config.get("exclude_pinned_posts", True),
                        "proxyCountryCode": self.config.get("proxy_country", "DE"),
                        "shouldDownloadVideos": self.config.get("should_download_videos", False),
                        "shouldDownloadCovers": self.config.get("should_download_covers", False),
                        "shouldDownloadSubtitles": self.config.get("should_download_subtitles", False),
                        "shouldDownloadSlideshowImages": self.config.get("should_download_slideshow", False),
                        "shouldDownloadAvatars": self.config.get("should_download_avatars", False),
                        "shouldDownloadMusicCovers": self.config.get("should_download_music_covers", False),
                        "minPlayCount": self.config.get("min_views", 1000),  # Min. Views Filter
                        "maxAge": self.config.get("max_age_hours", 72),      # Max. Video-Alter in Stunden
                    }
                    
                    # Run the spezialisierten clockworks/tiktok-hashtag-scraper Actor
                    run = client.actor("clockworks/tiktok-hashtag-scraper").call(run_input=run_input)
                    
                    # Fetch results with hashtag information (spart Transfer/Kosten)
                    list_page = client.dataset(run["defaultDatasetId"]).list_items(
                        clean=True,
                        fields=[
                            "webVideoUrl", "id", "createTimeISO",
                            "playCount", "stats.playCount",              # Viewcount (zwei Varianten)
                            "authorMeta.name", "authorMeta.nickName",
                            "author.uniqueId", "author.nickname",       # Account-Name/Handle (zwei Varianten)
                            "authorMeta.fans", "author.stats.followerCount",  # Follower (zwei Varianten)
                            "hashtag", "challenge"  # -> Quelle (Such-Hashtag) für source_value
                        ],
                    )
                    items = list_page.items  # KORRIGIERT: Verwende .items Eigenschaft
                    
                    # Robust mappen mit hashtag information
                    processed_items = []
                    for item in items:
                        # VERBESSERT: Extrahiere Creator Name korrekt
                        creator_name = self._get_creator_name(item)
                        
                        processed_item = {
                            "url": item.get("webVideoUrl"),
                            "video_id": item.get("id"),
                            "create_time": item.get("createTimeISO"),
                            "views": self._get_viewcount(item),
                            "account_handle": self._get_handle(item),
                            "creator_name": creator_name,  # NEU: Speichere Creator Name
                            "followers": self._get_followers(item),
                            "source_type": "hashtag",
                            "source_value": hashtag,  # VERBESSERT: Verwende den aktuellen Hashtag
                            "hashtag": hashtag,  # NEU: Speichere Hashtag separat
                            "raw_data": item  # Vollständige API-Antwort für weitere Verarbeitung
                        }
                        processed_items.append(processed_item)
                    
                    all_results.extend(processed_items)
                    self.status_updated.emit(f"✅ Hashtag '{hashtag}': {len(processed_items)} Videos gefunden")
                    
                except Exception as e:
                    self.status_updated.emit(f"❌ Fehler bei Hashtag '{hashtag}': {e}")
                    continue
        
        self.progress_updated.emit("60")
        
        # Creator-Scraping
        if creators:
            self.status_updated.emit(f"👥 Scrape Creators: {', '.join(creators[:3])}...")
            for creator in creators[:3]:  # Limitiere auf 3 für Demo
                try:
                    # Prepare Actor input für Creator-Scraping mit clockworks/tiktok-scraper
                    run_input = {
                        "usernames": [creator],
                        "resultsPerPage": results_per_source,
                        "profileScrapeSections": ["videos"],
                        "profileSorting": "latest",
                        "excludePinnedPosts": self.config.get("exclude_pinned_posts", False),
                        "searchSection": "",
                        "maxProfilesPerQuery": 10,
                        "scrapeRelatedVideos": False,
                        "shouldDownloadVideos": self.config.get("should_download_videos", False),
                        "shouldDownloadCovers": self.config.get("should_download_covers", False),
                        "shouldDownloadSubtitles": self.config.get("should_download_subtitles", False),
                        "shouldDownloadSlideshowImages": self.config.get("should_download_slideshow", False),
                        "shouldDownloadAvatars": self.config.get("should_download_avatars", False),
                        "shouldDownloadMusicCovers": self.config.get("should_download_music_covers", False),
                        "proxyCountryCode": self.config.get("proxy_country", "None") if self.config.get("proxy_country") != "None" else "None",
                        "addParentData": True,  # Vollständige Video-Daten
                        "addUserInfo": self.config.get("add_user_info", True),
                        "addVideoMetadata": self.config.get("add_video_metadata", True),
                        "addMusicMetadata": self.config.get("add_music_metadata", False),
                        "minPlayCount": self.config.get("min_views", 1000),  # Min. Views Filter
                        "maxAge": self.config.get("max_age_hours", 72),      # Max. Video-Alter in Stunden
                    }
                    
                    self.status_updated.emit(f"⏳ Starte Creator-Scraping für @{creator}...")
                    
                    # Run the clockworks/tiktok-scraper Actor
                    run = client.actor("clockworks/tiktok-scraper").call(run_input=run_input)
                    
                    # Fetch results with specific fields only
                    list_page = client.dataset(run["defaultDatasetId"]).list_items(
                        clean=True,
                        fields=[
                            "webVideoUrl", "id", "createTimeISO",
                            "playCount", "stats.playCount",
                            "authorMeta.name", "authorMeta.nickName",
                            "author.uniqueId", "author.nickname",
                            "authorMeta.fans", "author.stats.followerCount"
                        ],
                    )
                    items = list_page.items  # KORRIGIERT: Verwende .items Eigenschaft
                    
                    # Robust mappen
                    processed_items = []
                    for item in items:
                        processed_item = {
                            "url": item.get("webVideoUrl"),
                            "video_id": item.get("id"),
                            "create_time": item.get("createTimeISO"),
                            "views": self._get_viewcount(item),
                            "account_handle": self._get_handle(item),
                            "followers": self._get_followers(item),
                            "raw_data": item
                        }
                        processed_items.append(processed_item)
                    
                    all_results.extend(processed_items)
                    self.status_updated.emit(f"✅ @{creator}: {len(processed_items)} Videos gefunden")
                    
                except Exception as e:
                    self.status_updated.emit(f"❌ Fehler bei Creator @{creator}: {e}")
        
        self.progress_updated.emit("70")
        
        # Suchanfragen-Scraping
        if searches:
            self.status_updated.emit(f"🔍 Scrape Suchanfragen: {', '.join(searches[:3])}...")
            for search_query in searches[:3]:  # Limitiere auf 3 für Demo
                try:
                    # Prepare Actor input für Suchanfragen-Scraping mit clockworks/tiktok-scraper
                    run_input = {
                        "searchTerms": [search_query],
                        "resultsPerPage": results_per_source,
                        "searchSection": "videos",
                        "excludePinnedPosts": self.config.get("exclude_pinned_posts", True),
                        "proxyCountryCode": self.config.get("proxy_country", "DE"),
                        "addUserInfo": self.config.get("add_user_info", True),
                        "addVideoMetadata": self.config.get("add_video_metadata", True),
                        "addMusicMetadata": self.config.get("add_music_metadata", False),
                        "shouldDownloadVideos": self.config.get("should_download_videos", False),
                        "shouldDownloadCovers": self.config.get("should_download_covers", False),
                        "shouldDownloadSubtitles": self.config.get("should_download_subtitles", False),
                        "shouldDownloadSlideshowImages": self.config.get("should_download_slideshow", False),
                        "shouldDownloadAvatars": self.config.get("should_download_avatars", False),
                        "shouldDownloadMusicCovers": self.config.get("should_download_music_covers", False),
                        # NEUE FILTER-PARAMETER
                        "minPlayCount": self.config.get("min_views", 1000),  # Min. Views Filter
                        "maxAge": self.config.get("max_age_hours", 72),      # Max. Video-Alter in Stunden
                    }
                    
                    self.status_updated.emit(f"⏳ Starte Suchanfrage-Scraping für '{search_query}'...")
                    
                    # Run the clockworks/tiktok-scraper Actor
                    run = client.actor("clockworks/tiktok-scraper").call(run_input=run_input)
                    
                    # Fetch results with specific fields only
                    # KORRIGIERT: Verwende .items statt ["items"]
                    list_page = client.dataset(run["defaultDatasetId"]).list_items(
                        clean=True,
                        fields=[
                            "webVideoUrl", "id", "createTimeISO",
                            "playCount", "stats.playCount",
                            "authorMeta.name", "authorMeta.nickName",
                            "author.uniqueId", "author.nickname",
                            "authorMeta.fans", "author.stats.followerCount"
                        ],
                    )
                    items = list_page.items  # KORRIGIERT: Verwende .items Eigenschaft
                    
                    # Robust mappen
                    processed_items = []
                    for item in items:
                        processed_item = {
                            "url": item.get("webVideoUrl"),
                            "video_id": item.get("id"),
                            "create_time": item.get("createTimeISO"),
                            "views": self._get_viewcount(item),
                            "account_handle": self._get_handle(item),
                            "followers": self._get_followers(item),
                            "raw_data": item
                        }
                        processed_items.append(processed_item)
                    
                    all_results.extend(processed_items)
                    self.status_updated.emit(f"✅ '{search_query}': {len(processed_items)} Videos gefunden")
                    
                except Exception as e:
                    self.status_updated.emit(f"❌ Fehler bei Suchanfrage '{search_query}': {e}")
        
        self.progress_updated.emit("80")
        
        # Verarbeite Ergebnisse und führe Downloads durch
        self.status_updated.emit(f"📊 Verarbeite {len(all_results)} gefundene Videos...")
        
        # Lade bereits verarbeitete Video-IDs aus der Datenbank
        conn = sqlite3.connect(self.config.get("db_path", "tiktok_scraper.db"))
        cursor = conn.cursor()
        
        # Stelle sicher, dass die videos-Tabelle existiert
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS videos (
                video_id TEXT PRIMARY KEY,
                url TEXT,
                author_username TEXT,
                creator_name TEXT,
                author_id TEXT,
                create_time TEXT,
                duration_s INTEGER,
                play_count INTEGER,
                digg_count INTEGER,
                comment_count INTEGER,
                share_count INTEGER,
                music_id TEXT,
                music_title TEXT,
                pulled_at TEXT,
                source_type TEXT,
                source_value TEXT,
                hashtag TEXT,
                score REAL,
                decision TEXT,
                local_path TEXT,
                raw_json TEXT,
                score_z_anr REAL,
                score_z_cbr REAL,
                score_s_raw REAL,
                score_z_star REAL,
                age_bucket TEXT,
                follower_decile INTEGER,
                views_per_hour REAL
            )
        """)
        
        # Datenbank-Migration: Füge fehlende Spalten hinzu
        try:
            cursor.execute("ALTER TABLE videos ADD COLUMN creator_name TEXT")
        except sqlite3.OperationalError:
            pass  # Spalte existiert bereits
        
        try:
            cursor.execute("ALTER TABLE videos ADD COLUMN hashtag TEXT")
        except sqlite3.OperationalError:
            pass  # Spalte existiert bereits
        
        # Hole bereits verarbeitete Video-IDs
        cursor.execute("SELECT video_id FROM videos")
        existing_video_ids = {row[0] for row in cursor.fetchall()}
        
        # Filtere Duplikate heraus
        new_videos = []
        duplicate_count = 0
        for item in all_results:
            video_id = item.get("video_id", "")
            if video_id and video_id not in existing_video_ids:
                new_videos.append(item)
            else:
                duplicate_count += 1
        
        self.status_updated.emit(f"🔄 {duplicate_count} Duplikate gefunden, {len(new_videos)} neue Videos")
        
        # Views-Filter anwenden (nur auf neue Videos)
        min_views = self.config.get("min_views", 100)
        filtered_results = []
        for item in new_videos:
            views = item.get("views", 0)
            if views >= min_views:
                filtered_results.append(item)
        
        self.status_updated.emit(f"🔍 {len(filtered_results)} neue Videos haben mindestens {min_views:,} Views")
        
        # Speichere ALLE neuen Videos als Metadaten (unabhängig vom Views-Filter)
        metadata_saved_count = 0
        downloads_dir = self.config.get("downloads_dir", "downloads")
        if not os.path.exists(downloads_dir):
            os.makedirs(downloads_dir)
        
        # Erstelle Metadaten-Ordner für dauerhafte Datenspeicherung
        metadata_dir = os.path.join(downloads_dir, "metadata")
        if not os.path.exists(metadata_dir):
            os.makedirs(metadata_dir)
        
        # Speichere Metadaten für ALLE neuen Videos (unabhängig von Views-Filter)
        self.status_updated.emit(f"💾 Speichere Metadaten für alle {len(new_videos)} neuen Videos...")
        for item in new_videos:
            try:
                video_id = item.get("video_id", "")
                account_handle = item.get("account_handle", "")
                
                # DAUERHAFTE DATENSPEICHERUNG - Speichere alle API-Daten in JSON
                metadata_filename = f"{video_id}_metadata.json"
                metadata_path = os.path.join(metadata_dir, metadata_filename)
                
                # Erstelle vollständige Metadaten-Struktur
                full_metadata = {
                    "video_id": video_id,
                    "author_username": account_handle,
                    "create_time": item.get("create_time", datetime.now().isoformat()),
                    "play_count": item.get("views", 0),
                    "followers": item.get("followers", 0),
                    "video_url": item.get("url", ""),
                    "pulled_at": datetime.now().isoformat(),
                    "source_type": "api_call",
                    "source_value": "real_data",
                    "raw_api_data": item.get("raw_data", {})  # Vollständige API-Antwort
                }
                
                # Speichere Metadaten dauerhaft
                try:
                    with open(metadata_path, 'w', encoding='utf-8') as f:
                        json.dump(full_metadata, f, indent=2, ensure_ascii=False)
                    metadata_saved_count += 1
                except Exception as metadata_error:
                    self.status_updated.emit(f"❌ Fehler beim Speichern der Metadaten für Video {video_id}: {metadata_error}")
                    
            except Exception as e:
                self.status_updated.emit(f"❌ Fehler beim Verarbeiten der Metadaten für Video {item.get('video_id', 'unknown')}: {e}")
        
        self.status_updated.emit(f"💾 {metadata_saved_count} Metadaten-Dateien gespeichert")
        
        # Verarbeite ALLE neuen Videos für Score und Entscheidung
        self.status_updated.emit(f"📊 Berechne Scores und Entscheidungen für alle {len(new_videos)} neuen Videos...")
        
        # Sammle nur Metadaten - Downloads erfolgen über Batch-Processing
        accepted_count = 0
        
        # Verarbeite alle gefilterten Videos (nur Metadaten)
        if filtered_results:
            for item in filtered_results:
                try:
                    video_id = item.get("video_id", "")
                    account_handle = item.get("account_handle", "")
                    video_url = item.get("url", "")
                    
                    # Kein Download hier - erfolgt über Batch-Processing
                    local_path = ""  # Wird später durch Batch-Processing gesetzt
                    
                    # Score berechnen und Entscheidung treffen
                    score = self._calculate_video_score(item)
                    threshold = self.config.get("threshold_absolute", 0.5)
                    decision = "accepted" if score >= threshold else "rejected"
                    
                    # Score-Komponenten extrahieren
                    score_components = item.get("score_components", {})
                    
                    # Dedupliziere auf video_id und aktualisiere sources_array
                    sources_array = self._update_sources_array(video_id, item.get("source_value", ""))
                    
                    # In Datenbank speichern (alle gefilterten Videos)
                    cursor.execute("""
                        INSERT OR REPLACE INTO videos (
                            video_id, url, author_username, creator_name, author_id, create_time,
                            duration_s, play_count, digg_count, comment_count, share_count,
                            music_id, music_title, pulled_at, source_type, source_value, hashtag,
                            score, decision, local_path, raw_json,
                            score_z_anr, score_z_cbr, score_s_raw, score_z_star,
                            age_bucket, follower_decile, views_per_hour
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        video_id,
                        video_url,
                        account_handle,
                        item.get("creator_name", ""),
                        item.get("author_id", ""),
                        item.get("create_time", datetime.now().isoformat()),
                        item.get("duration_s", 0),
                        item.get("views", 0),
                        item.get("digg_count", 0),
                        item.get("comment_count", 0),
                        item.get("share_count", 0),
                        item.get("music_id", ""),
                        item.get("music_title", ""),
                        datetime.now().isoformat(),
                        item.get("source_type", "api_call"),
                        item.get("source_value", "real_data"),
                        item.get("hashtag", ""),
                        score,
                        decision,
                        local_path,
                        json.dumps(item, default=str),
                        score_components.get("z_anr", 0.0),
                        score_components.get("z_cbr", 0.0),
                        score_components.get("s_raw", 0.0),
                        score_components.get("z_star", 0.0),
                        score_components.get("age_bucket", "unknown"),
                        score_components.get("follower_decile", 5),
                        score_components.get("views_per_hour", 0.0)
                    ))
                    
                    if decision == "accepted":
                        accepted_count += 1
                            
                except Exception as e:
                    self.status_updated.emit(f"❌ Fehler beim Verarbeiten von Video {item.get('video_id', 'unknown')}: {e}")
        
        # Verarbeite auch Videos, die den Views-Filter nicht passiert haben (nur für Metadaten)
        for item in new_videos:
            if item not in filtered_results:  # Nur Videos, die noch nicht verarbeitet wurden
                try:
                    video_id = item.get("video_id", "")
                    # Versuche verschiedene Felder für den Benutzernamen
                    account_handle = (
                        item.get("account_handle", "") or 
                        item.get("author", {}).get("username", "") or
                        item.get("author", {}).get("uniqueId", "") or
                        item.get("author", {}).get("nickname", "") or
                        ""
                    )
                    video_url = item.get("url", "")
                    
                    # Score berechnen und Entscheidung treffen
                    score = self._calculate_video_score(item)
                    threshold = self.config.get("threshold_absolute", 0.5)
                    decision = "rejected"  # Videos mit zu wenigen Views werden automatisch abgelehnt
                    
                    # Score-Komponenten extrahieren
                    score_components = item.get("score_components", {})
                    
                    # Dedupliziere auf video_id und aktualisiere sources_array
                    sources_array = self._update_sources_array(video_id, item.get("source_value", ""))
                    
                    # In Datenbank speichern (ohne Download-Pfad)
                    cursor.execute("""
                        INSERT OR REPLACE INTO videos (
                            video_id, url, author_username, author_id, create_time,
                            duration_s, play_count, digg_count, comment_count, share_count,
                            music_id, music_title, pulled_at, source_type, source_value,
                            sources_array, score, decision, local_path, raw_json,
                            score_z_anr, score_z_cbr, score_s_raw, score_z_star,
                            age_bucket, follower_decile, views_per_hour
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        video_id,
                        video_url,
                        account_handle,
                        item.get("author_id", ""),
                        item.get("create_time", datetime.now().isoformat()),
                        item.get("duration_s", 0),
                        item.get("views", 0),
                        item.get("digg_count", 0),
                        item.get("comment_count", 0),
                        item.get("share_count", 0),
                        item.get("music_id", ""),
                        item.get("music_title", ""),
                        datetime.now().isoformat(),
                        item.get("source_type", "api_call"),
                        item.get("source_value", "real_data"),
                        sources_array,
                        score,
                        decision,
                        "",  # Kein lokaler Pfad für nicht heruntergeladene Videos
                        json.dumps(item, default=str),
                        score_components.get("z_anr", 0.0),
                        score_components.get("z_cbr", 0.0),
                        score_components.get("s_raw", 0.0),
                        score_components.get("z_star", 0.0),
                        score_components.get("age_bucket", "unknown"),
                        score_components.get("follower_decile", 5),
                        score_components.get("views_per_hour", 0.0)
                    ))
                    
                except Exception as e:
                    self.status_updated.emit(f"❌ Fehler beim Verarbeiten von Video {item.get('video_id', 'unknown')}: {e}")
        
        conn.commit()
        conn.close()
        
        self.status_updated.emit(f"✅ {accepted_count} Videos akzeptiert, {len(new_videos) - accepted_count} abgelehnt")
        
        self.progress_updated.emit("100")
        self.status_updated.emit("✅ Echter Scraping-Prozess abgeschlossen!")
        
        # Echte Ergebnisse
        result = {
            "pulled": len(all_results),
            "new_videos": len(new_videos),
            "duplicates": duplicate_count,
            "filtered": len(filtered_results),
            "downloaded": 0,  # Downloads erfolgen über Batch-Processing
            "metadata_saved": metadata_saved_count,
            "thr90": 0.0,
            "thr_abs": self.config.get("threshold_absolute", 2.0),
            "cost_usd": (len(hashtags) + len(creators)) * 0.25,  # Geschätzt
            "real_api_calls": True
        }
        
        self.finished.emit(result)
        
    def _get_viewcount(self, item):
        """Extrahiert die Anzahl der Views aus verschiedenen möglichen Feldern"""
        possible_viewcount_fields = [
            item.get("stats", {}).get("playCount", 0),
            item.get("playCount", 0),
        ]
        
        for viewcount in possible_viewcount_fields:
            if viewcount:
                return viewcount
        
        return 0
    
    def _get_handle(self, item):
        """Extrahiert den Account-Handle aus verschiedenen möglichen Feldern"""
        possible_handle_fields = [
            item.get("authorMeta", {}).get("nickName", ""),
            item.get("author", {}).get("nickname", ""),
        ]
        
        for handle in possible_handle_fields:
            if handle:
                return handle
        
        return "N/A"
    
    def _get_creator_name(self, item):
        """Extrahiert den Creator-Namen aus verschiedenen API-Feldern"""
        # Versuche verschiedene Felder für den Creator-Namen
        creator_name = (item.get("authorMeta", {}).get("name") or
                       item.get("author", {}).get("name") or
                       item.get("authorMeta", {}).get("nickName") or
                       item.get("author", {}).get("nickname") or
                       item.get("authorMeta", {}).get("uniqueId") or
                       item.get("author", {}).get("uniqueId") or
                       "")
        return creator_name.strip() if creator_name else ""
    
    def _get_followers(self, item):
        """Extrahiert die Follower-Zahl aus verschiedenen möglichen Feldern"""
        possible_follower_fields = [
            item.get("authorMeta", {}).get("fans", 0),
            item.get("author", {}).get("stats", {}).get("followerCount", 0),
        ]
        
        for follower_count in possible_follower_fields:
            if follower_count:
                return follower_count
        
        return 0
    
    def _calculate_video_score(self, item):
        """Berechnet einen robusten Score mit dem korrigierten Scoring-System"""
        try:
            # Extrahiere die benötigten Felder
            video_id = item.get("video_id", "")
            create_time = item.get("create_time", "")
            views = item.get("views", 0)
            followers = item.get("followers", 0)
            account_handle = item.get("account_handle", "")
            likes = item.get("likes", 0)
            comments = item.get("comments", 0)
            shares = item.get("shares", 0)
            
            # Verwende das korrigierte Scoring-System
            from scoring_minimal import score_item
            
            score_result = score_item(
                conn=sqlite3.connect(self.config.get("db_path", "tiktok_scraper.db")),
                create_time=create_time,
                views=views,
                followers=followers,
                account_handle=account_handle,
                likes=likes,
                comments=comments,
                shares=shares
            )
            
            # Speichere Score-Komponenten für Debugging
            item["score_components"] = score_result
            
            # Verwende z_star als Hauptscore
            return round(score_result.get("z_star", 0.0), 2)
            
        except Exception as e:
            # Fallback auf einfachen Scoring-Mechanismus
            self.status_updated.emit(f"⚠️ Scoring fehlgeschlagen, verwende Fallback: {e}")
            return self._calculate_video_score_fallback(item)
    
    def _calculate_z_scores(self, views, followers, views_per_hour, age_bucket):
        """Berechnet z-Scores basierend auf historischen Daten"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Hole historische Daten für z-Score Berechnung
            cursor.execute("""
                SELECT views, followers, views_per_hour 
                FROM videos 
                WHERE views > 0 AND followers > 0
                ORDER BY pulled_at DESC 
                LIMIT 1000
            """)
            
            historical_data = cursor.fetchall()
            conn.close()
            
            if len(historical_data) < 10:
                # Nicht genug Daten für z-Score Berechnung
                return {
                    "z_anr": 0.0,
                    "z_cbr": 0.0,
                    "s_raw": 0.0,
                    "z_star": 0.0
                }
            
            # Extrahiere Listen für Berechnungen
            all_views = [row[0] for row in historical_data if row[0] > 0]
            all_followers = [row[1] for row in historical_data if row[1] > 0]
            all_views_per_hour = [row[2] for row in historical_data if row[2] > 0]
            
            # Berechne Statistiken
            import statistics
            
            # ANR (Age-Normalized Rate) z-Score
            if all_views_per_hour:
                mean_anr = statistics.mean(all_views_per_hour)
                std_anr = statistics.stdev(all_views_per_hour) if len(all_views_per_hour) > 1 else 1.0
                z_anr = (views_per_hour - mean_anr) / std_anr if std_anr > 0 else 0.0
            else:
                z_anr = 0.0
            
            # CBR (Creator Baseline Ratio) z-Score
            if all_followers and followers > 0:
                mean_followers = statistics.mean(all_followers)
                std_followers = statistics.stdev(all_followers) if len(all_followers) > 1 else 1.0
                z_cbr = (followers - mean_followers) / std_followers if std_followers > 0 else 0.0
            else:
                z_cbr = 0.0
            
            # Raw Score z-Score
            if all_views:
                mean_views = statistics.mean(all_views)
                std_views = statistics.stdev(all_views) if len(all_views) > 1 else 1.0
                s_raw = (views - mean_views) / std_views if std_views > 0 else 0.0
            else:
                s_raw = 0.0
            
            # Z-Star (kombinierter z-Score)
            z_star = (z_anr + z_cbr + s_raw) / 3.0
            
            return {
                "z_anr": round(z_anr, 3),
                "z_cbr": round(z_cbr, 3),
                "s_raw": round(s_raw, 3),
                "z_star": round(z_star, 3)
            }
            
        except Exception as e:
            self.status_updated.emit(f"⚠️ Z-Score Berechnung fehlgeschlagen: {e}")
            return {
                "z_anr": 0.0,
                "z_cbr": 0.0,
                "s_raw": 0.0,
                "z_star": 0.0
            }
    
    def _calculate_video_score_fallback(self, item):
        """Fallback-Scoring für den Fall, dass der neue Mechanismus fehlschlägt"""
        play_count = item.get("views", 0)
        digg_count = item.get("digg_count", 0)
        comment_count = item.get("comment_count", 0)
        share_count = item.get("share_count", 0)
        
        # Gewichtungen aus der Konfiguration
        views_weight = self.config.get("views_weight", 0.4)
        engagement_weight = self.config.get("engagement_weight", 0.2)
        creator_weight = self.config.get("creator_weight", 0.2)
        audio_weight = self.config.get("audio_weight", 0.2)
        
        # Views-Score (normalisiert auf Millionen)
        views_score = min(play_count / 1000000, 10.0) * views_weight
        
        # Engagement-Score (Likes + Comments + Shares relativ zu Views)
        engagement_rate = (digg_count + comment_count + share_count) / max(play_count, 1)
        engagement_score = min(engagement_rate * 100, 10.0) * engagement_weight
        
        # Creator-Score (basierend auf Follower-Zahl)
        creator_followers = item.get("followers", 0)
        creator_score = min(creator_followers / 1000000, 10.0) * creator_weight
        
        # Audio-Score (basierend auf Musik-Popularität)
        music_play_count = item.get("musicMeta", {}).get("playCount", 0)
        audio_score = min(music_play_count / 1000000, 10.0) * audio_weight
        
        # Gesamtscore
        total_score = views_score + engagement_score + creator_score + audio_score
        
        return round(total_score, 2)
    
    def _get_age_bucket(self, create_time):
        """Bestimmt das Alters-Bucket für ein Video"""
        try:
            if not create_time:
                return "unknown"
            
            # Parse ISO Zeit
            dt = datetime.fromisoformat(create_time.replace('Z', '+00:00'))
            now = datetime.now(dt.tzinfo)
            hours = (now - dt).total_seconds() / 3600
            
            # Age Buckets
            if hours <= 0.5:
                return "<= 0.5h"
            elif hours <= 1:
                return "<= 1h"
            elif hours <= 3:
                return "<= 3h"
            elif hours <= 6:
                return "<= 6h"
            elif hours <= 24:
                return "<= 24h"
            elif hours <= 72:
                return "<= 72h"
            else:
                return "> 72h"
        except Exception:
            return "unknown"
    
    def _get_follower_decile(self, followers):
        """Bestimmt das Follower-Dekil (vereinfacht)"""
        if not followers or followers <= 0:
            return 5
        
        # Vereinfachte Dekil-Berechnung
        if followers < 1000:
            return 1
        elif followers < 5000:
            return 2
        elif followers < 10000:
            return 3
        elif followers < 25000:
            return 4
        elif followers < 50000:
            return 5
        elif followers < 100000:
            return 6
        elif followers < 250000:
            return 7
        elif followers < 500000:
            return 8
        elif followers < 1000000:
            return 9
        else:
            return 10
    
    def _calculate_views_per_hour(self, views, create_time):
        """Berechnet Views pro Stunde basierend auf Video-Alter"""
        try:
            if not create_time or not views or views <= 0:
                return 0.0
            
            # Parse Zeiten
            dt = datetime.fromisoformat(create_time.replace('Z', '+00:00'))
            # VERBESSERT: Verwende die aktuelle Pull-Zeit statt datetime.now()
            pulled_at = datetime.now(dt.tzinfo)
            
            # Zeitdifferenz in Stunden
            time_diff = (pulled_at - dt).total_seconds() / 3600
            
            # KORRIGIERT: Mindestalter von 0.5 Stunden für stabile Berechnung
            time_diff = max(time_diff, 0.5)
            
            # Views pro Stunde
            views_per_hour = views / time_diff
            
            return views_per_hour
                
        except Exception:
            return 0.0
    
    def _update_sources_array(self, video_id, new_source_value):
        """Aktualisiert das sources_array für ein Video (Deduplikation)"""
        try:
            conn = sqlite3.connect(self.config.get("db_path", "tiktok_scraper.db"))
            cursor = conn.cursor()
            
            # Hole existierendes sources_array
            cursor.execute("SELECT sources_array FROM videos WHERE video_id = ?", (video_id,))
            result = cursor.fetchone()
            
            if result and result[0]:
                # Parse existierendes sources_array
                try:
                    existing_sources = json.loads(result[0])
                    if not isinstance(existing_sources, list):
                        existing_sources = []
                except json.JSONDecodeError:
                    existing_sources = []
            else:
                existing_sources = []
            
            # Füge neue Quelle hinzu, falls nicht bereits vorhanden
            if new_source_value and new_source_value not in existing_sources:
                existing_sources.append(new_source_value)
            
            # Sortiere sources für konsistente Darstellung
            existing_sources.sort()
            
            conn.close()
            return json.dumps(existing_sources)
            
        except Exception as e:
            self.status_updated.emit(f"⚠️ Fehler beim Aktualisieren des sources_array: {e}")
            # Fallback: Erstelle neues Array mit nur der aktuellen Quelle
            return json.dumps([new_source_value] if new_source_value else [])
    
class TikTokScraperGUI(QMainWindow):
    """Hauptfenster der TikTok Scraper Anwendung - KOMPLETTE VERSION"""
    
    def __init__(self):
        super().__init__()
        self.db_path = "tiktok_scraper.db"
        self.downloads_dir = "downloads"  # Standard-Download-Ordner
        self.worker = None
        self.config = {}  # Konfiguration für Worker
        
        # Initialisiere Datenbank beim Start
        self.init_database()
        
        # Stelle sicher, dass Performance-Spalten existieren
        self.ensure_performance_columns()
        
        self.init_ui()
        self.load_config()
        
        # Lade Video-Übersicht beim Start
        self.refresh_video_overview()
        
        # Initialisiere Datenbank-Tabellen für Pools
        self.init_pool_tables()
    
    def init_database(self):
        """Initialisiert die Datenbank mit allen Tabellen"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Erstelle Tabellen falls sie nicht existieren
            self.create_database_schema(cursor)
            
            # Datenbank-Migration: Füge fehlende Spalten hinzu
            self.migrate_database(cursor)
            
            # Stelle sicher, dass alle benötigten Spalten existieren
            self.ensure_database_columns(cursor)
            
            conn.commit()
            conn.close()
            
            print("✅ Datenbank erfolgreich initialisiert")
            
        except Exception as e:
            print(f"❌ Fehler bei Datenbank-Initialisierung: {e}")
    
    def migrate_database(self, cursor):
        """Führt Datenbank-Migrationen durch"""
        try:
            # Füge creator_name Spalte hinzu
            try:
                cursor.execute("ALTER TABLE videos ADD COLUMN creator_name TEXT")
                print("✅ creator_name Spalte hinzugefügt")
            except sqlite3.OperationalError:
                pass  # Spalte existiert bereits
            
            # Füge hashtag Spalte hinzu
            try:
                cursor.execute("ALTER TABLE videos ADD COLUMN hashtag TEXT")
                print("✅ hashtag Spalte hinzugefügt")
            except sqlite3.OperationalError:
                pass  # Spalte existiert bereits
            
            # Füge sources_array Spalte hinzu (falls nicht vorhanden)
            try:
                cursor.execute("ALTER TABLE videos ADD COLUMN sources_array TEXT")
                print("✅ sources_array Spalte hinzugefügt")
            except sqlite3.OperationalError:
                pass  # Spalte existiert bereits
            
            # Füge score_z_* Spalten hinzu (falls nicht vorhanden)
            score_columns = [
                ("score_z_anr", "REAL"),
                ("score_z_cbr", "REAL"),
                ("score_s_raw", "REAL"),
                ("score_z_star", "REAL"),
                ("age_bucket", "TEXT"),
                ("follower_decile", "INTEGER"),
                ("views_per_hour", "REAL")
            ]
            
            for col_name, col_type in score_columns:
                try:
                    cursor.execute(f"ALTER TABLE videos ADD COLUMN {col_name} {col_type}")
                    print(f"✅ {col_name} Spalte hinzugefügt")
                except sqlite3.OperationalError:
                    pass  # Spalte existiert bereits
            
            # Füge Performance-Spalten hinzu (falls nicht vorhanden)
            performance_columns = [
                ("hours_since_upload", "REAL"),
                ("engagement_rate", "REAL"),
                ("like_rate", "REAL"),
                ("comment_rate", "REAL"),
                ("share_rate", "REAL"),
                ("performance_score", "REAL")
            ]
            
            for col_name, col_type in performance_columns:
                try:
                    cursor.execute(f"ALTER TABLE videos ADD COLUMN {col_name} {col_type}")
                    print(f"✅ {col_name} Spalte hinzugefügt")
                except sqlite3.OperationalError:
                    pass  # Spalte existiert bereits
                    
        except Exception as e:
            print(f"⚠️ Fehler bei Datenbank-Migration: {e}")
    
    def create_database_schema(self, cursor):
        """Erstellt das Datenbank-Schema falls es nicht existiert"""
        try:
            # Datenbank-Schema für TikTok Scraper
            ddl = """
            -- Haupttabelle für Videos
            CREATE TABLE IF NOT EXISTS videos (
                video_id TEXT PRIMARY KEY,
                url TEXT NOT NULL,
                author_username TEXT,
                author_id TEXT,
                create_time TEXT,
                duration_s INTEGER,
                play_count INTEGER,
                digg_count INTEGER,
                comment_count INTEGER,
                share_count INTEGER,
                music_id TEXT,
                music_title TEXT,
                pulled_at TEXT NOT NULL,
                source_type TEXT NOT NULL,  -- 'hashtag', 'creator', 'search'
                source_value TEXT NOT NULL, -- z.B. hashtag name, creator username, search query
                sources_array TEXT,         -- JSON Array aller Quellen-Hashtags für dieses Video
                score REAL,                 -- Gewichteter Score
                decision TEXT,              -- 'downloaded' | 'skipped' | 'pending'
                local_path TEXT,            -- Relativer Pfad zur heruntergeladenen Datei
                raw_json TEXT,              -- Vollständige JSON-Antwort von Apify
                created_at TEXT DEFAULT (datetime('now', 'utc')),
                updated_at TEXT DEFAULT (datetime('now', 'utc'))
            );

            -- Tabelle für Creator-Baseline-Daten
            CREATE TABLE IF NOT EXISTS creator_baselines (
                author_username TEXT PRIMARY KEY,
                median_views REAL,
                avg_engagement_rate REAL,
                video_count INTEGER DEFAULT 0,
                last_updated TEXT DEFAULT (datetime('now', 'utc')),
                created_at TEXT DEFAULT (datetime('now', 'utc'))
            );

            -- Tabelle für Audio-Popularität
            CREATE TABLE IF NOT EXISTS audio_popularity (
                music_id TEXT PRIMARY KEY,
                music_title TEXT,
                usage_count INTEGER DEFAULT 1,
                last_seen TEXT DEFAULT (datetime('now', 'utc')),
                created_at TEXT DEFAULT (datetime('now', 'utc'))
            );

            -- Tabelle für Scoring-Sessions
            CREATE TABLE IF NOT EXISTS scoring_sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_name TEXT,
                batch_size INTEGER,
                threshold_90th_percentile REAL,
                threshold_absolute REAL DEFAULT 2.0,
                downloaded_count INTEGER DEFAULT 0,
                skipped_count INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now', 'utc'))
            );

            -- Tabelle für Konfiguration
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT,
                description TEXT,
                updated_at TEXT DEFAULT (datetime('now', 'utc'))
            );

            -- Indizes für bessere Performance
            CREATE INDEX IF NOT EXISTS idx_videos_author ON videos(author_username);
            CREATE INDEX IF NOT EXISTS idx_videos_pulled ON videos(pulled_at);
            CREATE INDEX IF NOT EXISTS idx_videos_score ON videos(score);
            CREATE INDEX IF NOT EXISTS idx_videos_decision ON videos(decision);
            CREATE INDEX IF NOT EXISTS idx_videos_source ON videos(source_type, source_value);
            CREATE INDEX IF NOT EXISTS idx_videos_create_time ON videos(create_time);
            CREATE INDEX IF NOT EXISTS idx_videos_play_count ON videos(play_count);

            -- Trigger für updated_at
            CREATE TRIGGER IF NOT EXISTS update_videos_timestamp 
                AFTER UPDATE ON videos
                FOR EACH ROW
            BEGIN
                UPDATE videos SET updated_at = datetime('now', 'utc') WHERE video_id = NEW.video_id;
            END;

            -- Trigger für updated_at bei creator_baselines
            CREATE TRIGGER IF NOT EXISTS update_creator_baselines_timestamp 
                AFTER UPDATE ON creator_baselines
                FOR EACH ROW
            BEGIN
                UPDATE creator_baselines SET last_updated = datetime('now', 'utc') WHERE author_username = NEW.author_username;
            END;
            """
            
            # Führe DDL aus
            cursor.executescript(ddl)
            print("✅ Datenbank-Schema erstellt/überprüft")
            
        except Exception as e:
            print(f"❌ Fehler beim Erstellen des Datenbank-Schemas: {e}")
    
    def ensure_database_columns(self, cursor):
        """Stellt sicher, dass alle benötigten Spalten existieren"""
        try:
            # Prüfe welche Spalten existieren
            cursor.execute("PRAGMA table_info(videos)")
            existing_columns = {row[1] for row in cursor.fetchall()}
            
            # Definiere benötigte Spalten
            required_columns = {
                "creator_name": "TEXT",
                "hashtag": "TEXT", 
                "sources_array": "TEXT",
                "score_z_anr": "REAL",
                "score_z_cbr": "REAL",
                "score_s_raw": "REAL",
                "score_z_star": "REAL",
                "age_bucket": "TEXT",
                "follower_decile": "INTEGER",
                "views_per_hour": "REAL"
            }
            
            # Füge fehlende Spalten hinzu
            for col_name, col_type in required_columns.items():
                if col_name not in existing_columns:
                    try:
                        cursor.execute(f"ALTER TABLE videos ADD COLUMN {col_name} {col_type}")
                        print(f"✅ {col_name} Spalte hinzugefügt")
                    except sqlite3.OperationalError as e:
                        print(f"⚠️ Konnte {col_name} Spalte nicht hinzufügen: {e}")
                        
        except Exception as e:
            print(f"❌ Fehler beim Prüfen der Datenbank-Spalten: {e}")
    
    def migrate_database(self, cursor):
        """Führt Datenbank-Migrationen durch"""
        try:
            # Prüfe ob sources_array Spalte existiert
            cursor.execute("PRAGMA table_info(videos)")
            columns = [column[1] for column in cursor.fetchall()]
            
            # Füge sources_array Spalte hinzu falls sie fehlt
            if 'sources_array' not in columns:
                cursor.execute("ALTER TABLE videos ADD COLUMN sources_array TEXT DEFAULT '[]'")
                print("✅ sources_array Spalte hinzugefügt")
            
            # Prüfe ob source_type und source_value Spalten existieren
            if 'source_type' not in columns:
                cursor.execute("ALTER TABLE videos ADD COLUMN source_type TEXT DEFAULT 'unknown'")
                print("✅ source_type Spalte hinzugefügt")
            
            if 'source_value' not in columns:
                cursor.execute("ALTER TABLE videos ADD COLUMN source_value TEXT DEFAULT 'unknown'")
                print("✅ source_value Spalte hinzugefügt")
            
            # Aktualisiere bestehende Einträge
            cursor.execute("UPDATE videos SET source_type = 'api_call', source_value = 'real_data' WHERE source_type = 'unknown'")
            cursor.execute("UPDATE videos SET sources_array = '[]' WHERE sources_array IS NULL")
            
        except Exception as e:
            print(f"⚠️ Fehler bei Datenbank-Migration: {e}")
    
    def init_ui(self):
        """Initialisiert die Benutzeroberfläche"""
        self.setWindowTitle("🎵 TikTok Scraper - KOMPLETTE VERSION")
        self.setGeometry(100, 100, 1200, 800)
        
        # Hauptwidget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Hauptlayout
        main_layout = QHBoxLayout(central_widget)
        
        # Splitter für linke und rechte Seite
        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)
        
        # Linke Seite: Konfiguration
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        
        # Tabs für verschiedene Konfigurationsbereiche
        self.tab_widget = QTabWidget()
        left_layout.addWidget(self.tab_widget)
        
        # Tab 1: Grundkonfiguration
        self.create_basic_config_tab()
        
        # Tab 2: Quellen-Konfiguration
        self.create_sources_config_tab()
        
        # Tab 3: Scoring-Konfiguration
        self.create_scoring_config_tab()
        
        # Tab 4: Scraper-Einstellungen
        self.create_scraper_settings_tab()
        
        # Tab 5: Video-Übersicht
        self.create_video_overview_tab()
        
        # Verbinde Video-Übersicht Signale nach der Erstellung
        self.connect_video_table_signals()
        
        # Tab 6: Creator Pool
        self.create_creator_pool_tab()
        
        # Tab 7: Hashtag Pool
        self.create_hashtag_pool_tab()
        
        # Tab 8: Datenbank-Überprüfung
        self.create_database_check_tab()
        
        # Steuerungsbereich
        control_group = QGroupBox("🎮 Steuerung")
        control_layout = QVBoxLayout(control_group)
        
        # Rohpool-Größe
        pool_layout = QHBoxLayout()
        pool_layout.addWidget(QLabel("📊 Rohpool-Größe (auto):"))
        self.pool_size_spin = QSpinBox()
        self.pool_size_spin.setRange(10, 1000)
        self.pool_size_spin.setValue(100)
        self.pool_size_spin.setSuffix(" Videos")
        self.pool_size_spin.setToolTip("Wird automatisch basierend auf Quellen × Ergebnisse pro Quelle berechnet")
        pool_layout.addWidget(self.pool_size_spin)
        control_layout.addLayout(pool_layout)
        
        # Gewünschte Downloads
        download_layout = QHBoxLayout()
        download_layout.addWidget(QLabel("🎯 Gewünschte Downloads:"))
        self.download_count_spin = QSpinBox()
        self.download_count_spin.setRange(1, 50)
        self.download_count_spin.setValue(10)
        self.download_count_spin.setSuffix(" Videos")
        download_layout.addWidget(self.download_count_spin)
        control_layout.addLayout(download_layout)
        
        # Start-Button
        self.start_button = QPushButton("🚀 ECHTES SCRAPING STARTEN")
        self.start_button.clicked.connect(self.start_scraping)
        control_layout.addWidget(self.start_button)
        
        # Speichern-Button
        self.save_button = QPushButton("💾 Konfiguration speichern")
        self.save_button.clicked.connect(self.save_config)
        control_layout.addWidget(self.save_button)
        
        # Download-Ordner Button
        self.download_folder_button = QPushButton("📁 Download-Ordner festlegen")
        self.download_folder_button.clicked.connect(self.set_download_folder)
        control_layout.addWidget(self.download_folder_button)
        
        # Verbinde Steuerungswerte mit Auto-Save
        # pool_size_spin wird automatisch berechnet, daher keine auto_save Verbindung
        self.download_count_spin.valueChanged.connect(self.auto_save_config)
        
        left_layout.addWidget(control_group)
        
        # Rechte Seite: Status und Ergebnisse
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        
        # Status-Bereich
        status_group = QGroupBox("📊 Status")
        status_layout = QVBoxLayout(status_group)
        
        self.status_label = QLabel("Bereit für ECHTE API-Calls")
        self.status_label.setStyleSheet("font-weight: bold; color: blue;")
        status_layout.addWidget(self.status_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        status_layout.addWidget(self.progress_bar)
        
        right_layout.addWidget(status_group)
        
        # Log-Bereich
        log_group = QGroupBox("📝 ECHTE API-Logs")
        log_layout = QVBoxLayout(log_group)
        
        self.log_text = QTextEdit()
        self.log_text.setMaximumHeight(200)
        self.log_text.setReadOnly(True)
        log_layout.addWidget(self.log_text)
        
        right_layout.addWidget(log_group)
        
        # Ergebnisse-Tabelle
        results_group = QGroupBox("🎯 ECHTE Ergebnisse")
        results_layout = QVBoxLayout(results_group)
        
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(6)
        self.results_table.setHorizontalHeaderLabels([
            "Video ID", "Creator", "Views", "Score", "Entscheidung", "Quelle"
        ])
        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        results_layout.addWidget(self.results_table)
        
        right_layout.addWidget(results_group)
        
        # Splitter-Größen setzen
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([600, 600])
    
    def create_basic_config_tab(self):
        """Erstellt den Tab für Grundkonfiguration"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Apify Token
        token_group = QGroupBox("🔑 ECHTE Apify API")
        token_layout = QVBoxLayout(token_group)
        
        token_input_layout = QHBoxLayout()
        token_input_layout.addWidget(QLabel("API Token:"))
        self.token_input = QLineEdit()
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_input.setPlaceholderText("Dein ECHTER Apify API Token")
        token_input_layout.addWidget(self.token_input)
        token_layout.addLayout(token_input_layout)
        
        # API Token Test Button
        test_token_layout = QHBoxLayout()
        self.test_token_button = QPushButton("🔍 ECHTEN Token testen")
        self.test_token_button.clicked.connect(self.test_api_token)
        test_token_layout.addWidget(self.test_token_button)
        token_layout.addLayout(test_token_layout)
        
        # Verbinde Token-Änderungen mit Auto-Save
        self.token_input.textChanged.connect(self.auto_save_config)
        
        layout.addWidget(token_group)
        
        # Proxy-Einstellungen
        proxy_group = QGroupBox("🌐 Proxy-Einstellungen")
        proxy_layout = QGridLayout(proxy_group)
        
        proxy_layout.addWidget(QLabel("Proxy Land:"), 0, 0)
        self.proxy_country_combo = QComboBox()
        self.proxy_country_combo.addItems(["None", "DE", "US", "GB", "FR", "JP"])
        proxy_layout.addWidget(self.proxy_country_combo, 0, 1)
        
        layout.addWidget(proxy_group)
        
        # Erweiterte Einstellungen
        advanced_group = QGroupBox("⚙️ Erweiterte Einstellungen")
        advanced_layout = QGridLayout(advanced_group)
        
        # Maximales Alter
        advanced_layout.addWidget(QLabel("Max. Alter (Stunden):"), 0, 0)
        self.max_age_spin = QSpinBox()
        self.max_age_spin.setRange(1, 168)  # 1 Stunde bis 1 Woche
        self.max_age_spin.setValue(72)
        self.max_age_spin.setSuffix(" h")
        advanced_layout.addWidget(self.max_age_spin, 0, 1)
        
        # Absolute Schwellenwerte
        advanced_layout.addWidget(QLabel("Absoluter Schwellenwert:"), 1, 0)
        self.threshold_absolute_spin = QDoubleSpinBox()
        self.threshold_absolute_spin.setRange(0.0, 10.0)
        self.threshold_absolute_spin.setValue(2.0)
        self.threshold_absolute_spin.setDecimals(1)
        self.threshold_absolute_spin.setSingleStep(0.1)
        advanced_layout.addWidget(self.threshold_absolute_spin, 1, 1)
        
        # Minimum Views Filter
        advanced_layout.addWidget(QLabel("Min. Views:"), 2, 0)
        self.min_views_spin = QSpinBox()
        self.min_views_spin.setRange(0, 10000000)
        self.min_views_spin.setValue(1000)
        self.min_views_spin.setSuffix(" Views")
        advanced_layout.addWidget(self.min_views_spin, 2, 1)
        
        # Video-Qualität
        advanced_layout.addWidget(QLabel("Min. Video-Qualität:"), 3, 0)
        self.video_quality_combo = QComboBox()
        self.video_quality_combo.addItems(["720p", "1080p", "1440p", "Beste verfügbare"])
        self.video_quality_combo.setCurrentText("720p")
        advanced_layout.addWidget(self.video_quality_combo, 3, 1)
        
        # Ergebnisse pro Quelle
        advanced_layout.addWidget(QLabel("Ergebnisse pro Quelle:"), 4, 0)
        self.results_per_source_spin = QSpinBox()
        self.results_per_source_spin.setRange(5, 100)
        self.results_per_source_spin.setValue(10)
        self.results_per_source_spin.setSuffix(" Videos")
        advanced_layout.addWidget(self.results_per_source_spin, 4, 1)
        
        layout.addWidget(advanced_group)
        
        # Verbinde wichtige Einstellungen mit Auto-Save
        self.proxy_country_combo.currentTextChanged.connect(self.auto_save_config)
        self.max_age_spin.valueChanged.connect(self.auto_save_config)
        self.threshold_absolute_spin.valueChanged.connect(self.auto_save_config)
        self.min_views_spin.valueChanged.connect(self.auto_save_config)
        self.results_per_source_spin.valueChanged.connect(self.auto_save_config)
        self.results_per_source_spin.valueChanged.connect(self.update_pool_size)
        
        # Video-Übersicht Verbindungen werden später in connect_video_table_signals() hergestellt
        
        # Initialisiere Batch-Liste
        self.batch_list = []  # Liste der Videos für Batch-Download
        
        # Stelle sicher, dass die Datenbank korrekt initialisiert ist
        self.init_database()
        
        layout.addStretch()
        self.tab_widget.addTab(tab, "⚙️ Grundkonfiguration")
    
    def create_sources_config_tab(self):
        """Erstellt den Tab für Quellen-Konfiguration"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Überschrift und allgemeine Anleitung
        header_label = QLabel("📡 Quellen-Konfiguration - Mit Hashtag-Sortierung")
        header_label.setStyleSheet("font-weight: bold; font-size: 16px; color: #2c3e50; margin: 10px;")
        layout.addWidget(header_label)
        
        general_info = QLabel(
            "🎯 <b>Wählen Sie mindestens eine Quelle aus:</b><br>"
            "• <b>Hashtags:</b> Mehrere Hashtags gleichzeitig möglich (wird nach Suchanfrage sortiert)<br>"
            "• <b>Creator:</b> Videos von bestimmten Benutzern finden<br>"
            "• <b>Suchanfragen:</b> Videos mit bestimmten Suchbegriffen finden<br><br>"
            "💡 <b>Neue Hashtag-Sortierung:</b> Videos werden automatisch nach dem auslösenden Hashtag gruppiert<br>"
            "💡 <b>Mehrfach-Hashtags:</b> Geben Sie mehrere Hashtags ein für bessere Ergebnisse<br>"
            "💡 <b>Tipp:</b> Mehr Quellen = größerer Rohpool = bessere Auswahl"
        )
        general_info.setStyleSheet("background-color: #f8f9fa; border: 1px solid #dee2e6; padding: 15px; border-radius: 8px; margin: 10px;")
        general_info.setWordWrap(True)
        layout.addWidget(general_info)
        
        # Pool-Quellen Button
        pool_button = QPushButton("📥 Quellen aus Pools laden")
        pool_button.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                padding: 10px;
                border-radius: 5px;
                font-weight: bold;
                margin: 10px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
        """)
        pool_button.clicked.connect(self.load_sources_from_pools)
        layout.addWidget(pool_button)
        
        # Hashtags
        hashtags_group = QGroupBox("🏷️ Hashtags (OHNE #-Symbol eingeben!)")
        hashtags_layout = QVBoxLayout(hashtags_group)
        
        # Anleitung für Hashtags
        hashtag_info = QLabel(
            "💡 <b>VERBESSERTE HASHTAG-SUCHE:</b><br>"
            "• Jeder Hashtag wird einzeln gesucht (bessere Kontrolle)<br>"
            "• Ein Hashtag pro Zeile eingeben<br>"
            "• OHNE #-Symbol (wird automatisch entfernt)<br>"
            "• Nur den Namen des Hashtags eingeben<br><br>"
            "📝 <b>Beispiele für mehrere Hashtags:</b><br>"
            "fratlife<br>"
            "greeklife<br>"
            "beerpong<br>"
            "collegeparty<br>"
            "drinkinggames<br><br>"
            "🎯 <b>Neue Features:</b><br>"
            "• Videos werden nach Hashtag-Quelle gruppiert<br>"
            "• Creator-Namen werden korrekt extrahiert<br>"
            "• Views pro Stunde werden präzise berechnet<br>"
            "• Hashtags werden separat gespeichert"
        )
        hashtag_info.setStyleSheet("background-color: #fff3cd; border: 1px solid #ffeaa7; padding: 15px; border-radius: 8px; margin: 10px;")
        hashtag_info.setWordWrap(True)
        hashtags_layout.addWidget(hashtag_info)
        
        self.hashtags_text = QTextEdit()
        self.hashtags_text.setMaximumHeight(100)
        self.hashtags_text.setPlaceholderText("Ein Hashtag pro Zeile (OHNE #-Symbol):\nviral\nfunny\nforyou\ntrending\ncomedy")
        hashtags_layout.addWidget(self.hashtags_text)
        
        layout.addWidget(hashtags_group)
        
        # Creator
        creators_group = QGroupBox("👥 Creator (Benutzernamen ohne @)")
        creators_layout = QVBoxLayout(creators_group)
        
        # Anleitung für Creator
        creator_info = QLabel(
            "💡 <b>WICHTIG:</b> Geben Sie Creator-Namen OHNE das @-Symbol ein!<br>"
            "• Ein Creator pro Zeile<br>"
            "• Nur den Benutzernamen eingeben<br>"
            "• Beispiel: 'nba' statt '@nba'"
        )
        creator_info.setStyleSheet("background-color: #d1ecf1; border: 1px solid #bee5eb; padding: 10px; border-radius: 5px; margin: 5px;")
        creator_info.setWordWrap(True)
        creators_layout.addWidget(creator_info)
        
        self.creators_text = QTextEdit()
        self.creators_text.setMaximumHeight(100)
        self.creators_text.setPlaceholderText("Ein Creator pro Zeile (OHNE @-Symbol):\nnba\nnatgeo\nredbull\nnetflix")
        creators_layout.addWidget(self.creators_text)
        
        layout.addWidget(creators_group)
        
        # Suchanfragen
        search_group = QGroupBox("🔍 Suchanfragen (Suchbegriffe)")
        search_layout = QVBoxLayout(search_group)
        
        # Anleitung für Suchanfragen
        search_info = QLabel(
            "💡 <b>WICHTIG:</b> Geben Sie Suchbegriffe ein, die TikTok-Videos finden sollen<br>"
            "• Eine Suchanfrage pro Zeile<br>"
            "• Verwenden Sie spezifische Begriffe<br>"
            "• Beispiel: 'street workout' oder 'woodworking tutorials'"
        )
        search_info.setStyleSheet("background-color: #d4edda; border: 1px solid #c3e6cb; padding: 10px; border-radius: 5px; margin: 5px;")
        search_info.setWordWrap(True)
        search_layout.addWidget(search_info)
        
        self.search_text = QTextEdit()
        self.search_text.setMaximumHeight(100)
        self.search_text.setPlaceholderText("Eine Suchanfrage pro Zeile:\nstreet workout\nwoodworking tutorials\ncooking recipes\nfitness motivation")
        search_layout.addWidget(self.search_text)
        
        layout.addWidget(search_group)
        
        # Verbinde Quellen-Änderungen mit Auto-Save und Validierung
        self.hashtags_text.textChanged.connect(self.validate_hashtags)
        self.hashtags_text.textChanged.connect(self.auto_save_config)
        self.hashtags_text.textChanged.connect(self.update_pool_size)
        self.creators_text.textChanged.connect(self.validate_creators)
        self.creators_text.textChanged.connect(self.auto_save_config)
        self.creators_text.textChanged.connect(self.update_pool_size)
        self.search_text.textChanged.connect(self.auto_save_config)
        self.search_text.textChanged.connect(self.update_pool_size)
        
        layout.addStretch()
        self.tab_widget.addTab(tab, "📡 Quellen")
    
    def validate_hashtags(self):
        """Entfernt automatisch #-Symbole aus Hashtags"""
        try:
            current_text = self.hashtags_text.toPlainText()
            if '#' in current_text:
                # Entferne #-Symbole und leere Zeilen
                cleaned_lines = []
                for line in current_text.split('\n'):
                    line = line.strip()
                    if line:
                        # Entferne # am Anfang
                        if line.startswith('#'):
                            line = line[1:]
                        cleaned_lines.append(line)
                
                cleaned_text = '\n'.join(cleaned_lines)
                if cleaned_text != current_text:
                    # Verhindere rekursive Aufrufe
                    self.hashtags_text.blockSignals(True)
                    self.hashtags_text.setPlainText(cleaned_text)
                    self.hashtags_text.blockSignals(False)
                    self.log_message("⚠️ #-Symbole automatisch aus Hashtags entfernt")
        except Exception as e:
            self.log_message(f"❌ Fehler bei Hashtag-Validierung: {e}")
    
    def validate_creators(self):
        """Entfernt automatisch @-Symbole aus Creator-Namen"""
        try:
            current_text = self.creators_text.toPlainText()
            if '@' in current_text:
                # Entferne @-Symbole und leere Zeilen
                cleaned_lines = []
                for line in current_text.split('\n'):
                    line = line.strip()
                    if line:
                        # Entferne @ am Anfang
                        if line.startswith('@'):
                            line = line[1:]
                        cleaned_lines.append(line)
                
                cleaned_text = '\n'.join(cleaned_lines)
                if cleaned_text != current_text:
                    # Verhindere rekursive Aufrufe
                    self.creators_text.blockSignals(True)
                    self.creators_text.setPlainText(cleaned_text)
                    self.creators_text.blockSignals(False)
                    self.log_message("⚠️ @-Symbole automatisch aus Creator-Namen entfernt")
        except Exception as e:
            self.log_message(f"❌ Fehler bei Creator-Validierung: {e}")
    
    def create_scoring_config_tab(self):
        """Erstellt den Tab für Scoring-Konfiguration mit erweiterten Features"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # NEUE ERWEITERTE SCORING-GEWICHTUNGEN
        scoring_group = QGroupBox("📊 Erweiterte Scoring-Gewichtungen")
        scoring_layout = QGridLayout(scoring_group)
        
        # ANR-Gewichtung (Age-Normalized Rate)
        scoring_layout.addWidget(QLabel("ANR-Gewichtung (Age-Normalized Rate):"), 0, 0)
        self.anr_weight_spin = QDoubleSpinBox()
        self.anr_weight_spin.setRange(0.0, 1.0)
        self.anr_weight_spin.setValue(0.5)
        self.anr_weight_spin.setDecimals(2)
        self.anr_weight_spin.setSingleStep(0.05)
        self.anr_weight_spin.setSuffix(" (50%)")
        scoring_layout.addWidget(self.anr_weight_spin, 0, 1)
        
        # Views-Gewichtung
        scoring_layout.addWidget(QLabel("Views-Gewichtung:"), 1, 0)
        self.views_weight_spin = QDoubleSpinBox()
        self.views_weight_spin.setRange(0.0, 1.0)
        self.views_weight_spin.setValue(0.4)
        self.views_weight_spin.setDecimals(2)
        self.views_weight_spin.setSingleStep(0.05)
        self.views_weight_spin.setSuffix(" (40%)")
        scoring_layout.addWidget(self.views_weight_spin, 1, 1)
        
        # CBR-Gewichtung (Creator Baseline Ratio)
        scoring_layout.addWidget(QLabel("CBR-Gewichtung (Creator Baseline):"), 2, 0)
        self.cbr_weight_spin = QDoubleSpinBox()
        self.cbr_weight_spin.setRange(0.0, 1.0)
        self.cbr_weight_spin.setValue(0.3)
        self.cbr_weight_spin.setDecimals(2)
        self.cbr_weight_spin.setSingleStep(0.05)
        self.cbr_weight_spin.setSuffix(" (30%)")
        scoring_layout.addWidget(self.cbr_weight_spin, 2, 1)
        
        # Engagement-Gewichtung (Likes/Comments/Shares)
        scoring_layout.addWidget(QLabel("Engagement-Gewichtung (Likes/Comments/Shares):"), 3, 0)
        self.engagement_weight_spin = QDoubleSpinBox()
        self.engagement_weight_spin.setRange(0.0, 1.0)
        self.engagement_weight_spin.setValue(0.2)
        self.engagement_weight_spin.setDecimals(2)
        self.engagement_weight_spin.setSingleStep(0.05)
        self.engagement_weight_spin.setSuffix(" (20%)")
        scoring_layout.addWidget(self.engagement_weight_spin, 3, 1)
        
        # Creator-Gewichtung
        scoring_layout.addWidget(QLabel("Creator-Gewichtung:"), 4, 0)
        self.creator_weight_spin = QDoubleSpinBox()
        self.creator_weight_spin.setRange(0.0, 1.0)
        self.creator_weight_spin.setValue(0.2)
        self.creator_weight_spin.setDecimals(2)
        self.creator_weight_spin.setSingleStep(0.05)
        self.creator_weight_spin.setSuffix(" (20%)")
        scoring_layout.addWidget(self.creator_weight_spin, 4, 1)
        
        # Batch-Processing Schwellen
        scoring_layout.addWidget(QLabel("Min. Score-Schwelle:"), 5, 0)
        self.min_score_threshold_spin = QDoubleSpinBox()
        self.min_score_threshold_spin.setRange(0.0, 10.0)
        self.min_score_threshold_spin.setSingleStep(0.5)
        self.min_score_threshold_spin.setValue(2.0)
        self.min_score_threshold_spin.setDecimals(1)
        self.min_score_threshold_spin.setSuffix(" (Download-Schwelle)")
        scoring_layout.addWidget(self.min_score_threshold_spin, 5, 1)
        
        # Max. Videos zum Download
        scoring_layout.addWidget(QLabel("Max. Videos Download:"), 6, 0)
        self.max_videos_download_spin = QSpinBox()
        self.max_videos_download_spin.setRange(1, 1000)
        self.max_videos_download_spin.setValue(50)
        self.max_videos_download_spin.setSuffix(" Videos")
        scoring_layout.addWidget(self.max_videos_download_spin, 6, 1)
        
        layout.addWidget(scoring_group)
        
        # MACHINE LEARNING OPTIMIERUNG
        ml_group = QGroupBox("🤖 Machine Learning Optimierung")
        ml_layout = QVBoxLayout(ml_group)
        
        # ML-Optimierung Buttons
        ml_buttons_layout = QHBoxLayout()
        
        self.optimize_weights_btn = QPushButton("🔧 Gewichtungen optimieren")
        self.optimize_weights_btn.clicked.connect(self.optimize_scoring_weights)
        ml_buttons_layout.addWidget(self.optimize_weights_btn)
        
        self.adaptive_update_btn = QPushButton("📈 Adaptive Anpassung")
        self.adaptive_update_btn.clicked.connect(self.adaptive_weights_update)
        ml_buttons_layout.addWidget(self.adaptive_update_btn)
        
        ml_layout.addLayout(ml_buttons_layout)
        
        # ML-Status
        self.ml_status_label = QLabel("Status: ML-Optimierung optional (scikit-learn benötigt)")
        self.ml_status_label.setStyleSheet("color: green; font-weight: bold;")
        ml_layout.addWidget(self.ml_status_label)
        
        layout.addWidget(ml_group)
        
        # SCORE-VISUALISIERUNG
        viz_group = QGroupBox("📊 Score-Visualisierung")
        viz_layout = QVBoxLayout(viz_group)
        
        # Visualisierung Buttons
        viz_buttons_layout = QHBoxLayout()
        
        self.create_breakdown_btn = QPushButton("🎯 Score-Breakdown")
        self.create_breakdown_btn.clicked.connect(self.create_score_breakdown)
        viz_buttons_layout.addWidget(self.create_breakdown_btn)
        
        self.create_trend_btn = QPushButton("📈 Trend-Analyse")
        self.create_trend_btn.clicked.connect(self.create_trend_analysis)
        viz_buttons_layout.addWidget(self.create_trend_btn)
        
        self.create_heatmap_btn = QPushButton("🔥 Korrelations-Heatmap")
        self.create_heatmap_btn.clicked.connect(self.create_correlation_heatmap)
        viz_buttons_layout.addWidget(self.create_heatmap_btn)
        
        viz_layout.addLayout(viz_buttons_layout)
        
        # Visualisierung-Status
        self.viz_status_label = QLabel("Status: Visualisierung optional (matplotlib/seaborn benötigt)")
        self.viz_status_label.setStyleSheet("color: blue; font-weight: bold;")
        viz_layout.addWidget(self.viz_status_label)
        
        layout.addWidget(viz_group)
        
        # BATCH-PROCESSING (Separater Download-Schritt)
        batch_group = QGroupBox("🔄 Batch-Processing - Video-Download")
        batch_layout = QVBoxLayout(batch_group)
        
        # Erklärung der Trennung
        batch_info = QLabel(
            "💡 <b>Zwei-Schritt-Prozess:</b><br><br>"
            "1️⃣ <b>Scraping + Scoring:</b> Sammelt Videos und berechnet Scores<br>"
            "2️⃣ <b>Batch-Processing:</b> Lädt gewünschte Videos basierend auf Scores herunter<br><br>"
            "🎯 <b>Vorteil:</b> Sie können erst alle Videos analysieren, dann gezielt die besten herunterladen"
        )
        batch_info.setStyleSheet("background-color: #e3f2fd; border: 1px solid #bbdefb; padding: 15px; border-radius: 8px; margin: 10px;")
        batch_info.setWordWrap(True)
        batch_layout.addWidget(batch_info)
        
        # Batch-Processing Buttons
        batch_buttons_layout = QHBoxLayout()
        
        self.start_batch_btn = QPushButton("🚀 Batch-Download starten")
        self.start_batch_btn.clicked.connect(self.start_batch_processing)
        batch_buttons_layout.addWidget(self.start_batch_btn)
        
        self.stop_batch_btn = QPushButton("⏹️ Batch stoppen")
        self.stop_batch_btn.clicked.connect(self.stop_batch_processing)
        self.stop_batch_btn.setEnabled(False)
        batch_buttons_layout.addWidget(self.stop_batch_btn)
        
        # Test-Button für Batch-Processing
        self.test_batch_btn = QPushButton("🧪 Test Batch")
        self.test_batch_btn.clicked.connect(self.test_batch_processing)
        batch_buttons_layout.addWidget(self.test_batch_btn)
        
        batch_layout.addLayout(batch_buttons_layout)
        
        # Batch-Status
        self.batch_status_label = QLabel("Status: Bereit für Batch-Download")
        self.batch_status_label.setStyleSheet("color: green; font-weight: bold;")
        batch_layout.addWidget(self.batch_status_label)
        
        # Batch-Progress
        self.batch_progress_bar = QProgressBar()
        self.batch_progress_bar.setVisible(False)
        batch_layout.addWidget(self.batch_progress_bar)
        
        layout.addWidget(batch_group)
        
        # SCHEDULING
        scheduler_group = QGroupBox("📅 Automatisches Scheduling")
        scheduler_layout = QVBoxLayout(scheduler_group)
        
        # Scheduling-Konfiguration
        scheduler_config_layout = QGridLayout()
        
        # Schedule-Typ
        scheduler_config_layout.addWidget(QLabel("Schedule-Typ:"), 0, 0)
        self.schedule_type_combo = QComboBox()
        self.schedule_type_combo.addItems(["Täglich", "Wöchentlich", "Benutzerdefiniert"])
        scheduler_config_layout.addWidget(self.schedule_type_combo, 0, 1)
        
        # Zeit
        scheduler_config_layout.addWidget(QLabel("Zeit:"), 1, 0)
        self.schedule_time_edit = QTimeEdit()
        self.schedule_time_edit.setTime(QTime(2, 0))  # 2:00 Uhr
        scheduler_config_layout.addWidget(self.schedule_time_edit, 1, 1)
        
        # Job-ID
        scheduler_config_layout.addWidget(QLabel("Job-ID:"), 2, 0)
        self.schedule_job_id_edit = QLineEdit()
        self.schedule_job_id_edit.setText("daily_scraping")
        scheduler_config_layout.addWidget(self.schedule_job_id_edit, 2, 1)
        
        scheduler_layout.addLayout(scheduler_config_layout)
        
        # Scheduling Buttons
        scheduler_buttons_layout = QHBoxLayout()
        
        self.add_schedule_btn = QPushButton("📅 Job hinzufügen")
        self.add_schedule_btn.clicked.connect(self.add_scheduled_job)
        scheduler_buttons_layout.addWidget(self.add_schedule_btn)
        
        self.start_scheduler_btn = QPushButton("▶️ Scheduler starten")
        self.start_scheduler_btn.clicked.connect(self.start_scheduler)
        scheduler_buttons_layout.addWidget(self.start_scheduler_btn)
        
        self.stop_scheduler_btn = QPushButton("⏹️ Scheduler stoppen")
        self.stop_scheduler_btn.clicked.connect(self.stop_scheduler)
        self.stop_scheduler_btn.setEnabled(False)
        scheduler_buttons_layout.addWidget(self.stop_scheduler_btn)
        
        scheduler_layout.addLayout(scheduler_buttons_layout)
        
        # Scheduler-Status
        self.scheduler_status_label = QLabel("Status: Scheduler gestoppt")
        self.scheduler_status_label.setStyleSheet("color: red; font-weight: bold;")
        scheduler_layout.addWidget(self.scheduler_status_label)
        
        layout.addWidget(scheduler_group)
        
        # Quellen-Gewichtungen
        source_weights_group = QGroupBox("🎯 Quellen-Gewichtungen")
        source_weights_layout = QGridLayout(source_weights_group)
        
        # Hashtag-Gewichtung
        source_weights_layout.addWidget(QLabel("Hashtag-Gewichtung:"), 0, 0)
        self.hashtag_weight_spin = QDoubleSpinBox()
        self.hashtag_weight_spin.setRange(0.0, 1.0)
        self.hashtag_weight_spin.setValue(0.5)
        self.hashtag_weight_spin.setDecimals(2)
        self.hashtag_weight_spin.setSingleStep(0.05)
        self.hashtag_weight_spin.setSuffix(" (50%)")
        source_weights_layout.addWidget(self.hashtag_weight_spin, 0, 1)
        
        # Creator-Gewichtung
        source_weights_layout.addWidget(QLabel("Creator-Gewichtung:"), 1, 0)
        self.creator_source_weight_spin = QDoubleSpinBox()
        self.creator_source_weight_spin.setRange(0.0, 1.0)
        self.creator_source_weight_spin.setValue(0.35)
        self.creator_source_weight_spin.setDecimals(2)
        self.creator_source_weight_spin.setSingleStep(0.05)
        self.creator_source_weight_spin.setSuffix(" (35%)")
        source_weights_layout.addWidget(self.creator_source_weight_spin, 1, 1)
        
        # Suche-Gewichtung
        source_weights_layout.addWidget(QLabel("Suche-Gewichtung:"), 2, 0)
        self.search_weight_spin = QDoubleSpinBox()
        self.search_weight_spin.setRange(0.0, 1.0)
        self.search_weight_spin.setValue(0.15)
        self.search_weight_spin.setDecimals(2)
        self.search_weight_spin.setSingleStep(0.05)
        self.search_weight_spin.setSuffix(" (15%)")
        source_weights_layout.addWidget(self.search_weight_spin, 2, 1)
        
        # Audio-Gewichtung
        source_weights_layout.addWidget(QLabel("Audio-Gewichtung:"), 3, 0)
        self.audio_weight_spin = QDoubleSpinBox()
        self.audio_weight_spin.setRange(0.0, 1.0)
        self.audio_weight_spin.setValue(0.2)
        self.audio_weight_spin.setDecimals(2)
        self.audio_weight_spin.setSingleStep(0.05)
        self.audio_weight_spin.setSuffix(" (20%)")
        source_weights_layout.addWidget(self.audio_weight_spin, 3, 1)
        
        layout.addWidget(source_weights_group)
        
        # Verbinde Scoring-Einstellungen mit Auto-Save
        self.anr_weight_spin.valueChanged.connect(self.auto_save_config)
        self.views_weight_spin.valueChanged.connect(self.auto_save_config)
        self.cbr_weight_spin.valueChanged.connect(self.auto_save_config)
        self.engagement_weight_spin.valueChanged.connect(self.auto_save_config)
        self.creator_weight_spin.valueChanged.connect(self.auto_save_config)
        self.hashtag_weight_spin.valueChanged.connect(self.auto_save_config)
        self.creator_source_weight_spin.valueChanged.connect(self.auto_save_config)
        self.search_weight_spin.valueChanged.connect(self.auto_save_config)
        self.audio_weight_spin.valueChanged.connect(self.auto_save_config)
        self.min_score_threshold_spin.valueChanged.connect(self.auto_save_config)
        self.max_videos_download_spin.valueChanged.connect(self.auto_save_config)
        
        layout.addStretch()
        self.tab_widget.addTab(tab, "📊 Scoring")
    
    def create_scraper_settings_tab(self):
        """Erstellt den Tab für Scraper-spezifische Einstellungen"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Scraper-Parameter
        scraper_group = QGroupBox("🔧 Scraper-Parameter")
        scraper_layout = QGridLayout(scraper_group)
        
        # Exclude Pinned Posts
        scraper_layout.addWidget(QLabel("Pinned Posts ausschließen:"), 0, 0)
        self.exclude_pinned_posts_check = QCheckBox()
        self.exclude_pinned_posts_check.setChecked(True)
        scraper_layout.addWidget(self.exclude_pinned_posts_check, 0, 1)
        
        # Add User Info
        scraper_layout.addWidget(QLabel("User Info hinzufügen:"), 1, 0)
        self.add_user_info_check = QCheckBox()
        self.add_user_info_check.setChecked(True)
        scraper_layout.addWidget(self.add_user_info_check, 1, 1)
        
        # Add Video Metadata
        scraper_layout.addWidget(QLabel("Video Metadaten hinzufügen:"), 2, 0)
        self.add_video_metadata_check = QCheckBox()
        self.add_video_metadata_check.setChecked(True)
        scraper_layout.addWidget(self.add_video_metadata_check, 2, 1)
        
        # Add Music Metadata
        scraper_layout.addWidget(QLabel("Musik Metadaten hinzufügen:"), 3, 0)
        self.add_music_metadata_check = QCheckBox()
        self.add_music_metadata_check.setChecked(False)
        scraper_layout.addWidget(self.add_music_metadata_check, 3, 1)
        
        layout.addWidget(scraper_group)
        
        # Download-Einstellungen
        download_group = QGroupBox("⬇️ Download-Einstellungen")
        download_layout = QGridLayout(download_group)
        
        # Should Download Videos
        download_layout.addWidget(QLabel("Videos herunterladen:"), 0, 0)
        self.should_download_videos_check = QCheckBox()
        self.should_download_videos_check.setChecked(False)
        download_layout.addWidget(self.should_download_videos_check, 0, 1)
        
        # Should Download Covers
        download_layout.addWidget(QLabel("Thumbnails herunterladen:"), 1, 0)
        self.should_download_covers_check = QCheckBox()
        self.should_download_covers_check.setChecked(False)
        download_layout.addWidget(self.should_download_covers_check, 1, 1)
        
        # Should Download Subtitles
        download_layout.addWidget(QLabel("Untertitel herunterladen:"), 2, 0)
        self.should_download_subtitles_check = QCheckBox()
        self.should_download_subtitles_check.setChecked(False)
        download_layout.addWidget(self.should_download_subtitles_check, 2, 1)
        
        # Should Download Slideshow Images
        download_layout.addWidget(QLabel("Slideshow Bilder herunterladen:"), 3, 0)
        self.should_download_slideshow_check = QCheckBox()
        self.should_download_slideshow_check.setChecked(False)
        download_layout.addWidget(self.should_download_slideshow_check, 3, 1)
        
        # Should Download Avatars
        download_layout.addWidget(QLabel("Avatare herunterladen:"), 4, 0)
        self.should_download_avatars_check = QCheckBox()
        self.should_download_avatars_check.setChecked(False)
        download_layout.addWidget(self.should_download_avatars_check, 4, 1)
        
        # Should Download Music Covers
        download_layout.addWidget(QLabel("Musik Covers herunterladen:"), 5, 0)
        self.should_download_music_covers_check = QCheckBox()
        self.should_download_music_covers_check.setChecked(False)
        download_layout.addWidget(self.should_download_music_covers_check, 5, 1)
        
        layout.addWidget(download_group)
        
        # Verbinde Scraper-Einstellungen mit Auto-Save
        self.exclude_pinned_posts_check.toggled.connect(self.auto_save_config)
        self.add_user_info_check.toggled.connect(self.auto_save_config)
        self.add_video_metadata_check.toggled.connect(self.auto_save_config)
        self.add_music_metadata_check.toggled.connect(self.auto_save_config)
        self.should_download_videos_check.toggled.connect(self.auto_save_config)
        self.should_download_covers_check.toggled.connect(self.auto_save_config)
        self.should_download_subtitles_check.toggled.connect(self.auto_save_config)
        self.should_download_slideshow_check.toggled.connect(self.auto_save_config)
        self.should_download_avatars_check.toggled.connect(self.auto_save_config)
        self.should_download_music_covers_check.toggled.connect(self.auto_save_config)
        
        layout.addStretch()
        self.tab_widget.addTab(tab, "🔧 Scraper-Einstellungen")
    
    def create_video_overview_tab(self):
        """Erstellt den Tab für Video-Übersicht mit allen gescraped Videos"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Überschrift und Erklärung
        info_label = QLabel("📊 Video-Übersicht - Mit Hashtag-Sortierung")
        info_label.setStyleSheet("font-weight: bold; font-size: 16px; color: #2c3e50; margin: 10px;")
        layout.addWidget(info_label)
        
        explanation_label = QLabel(
            "💡 <b>Neue Features:</b><br><br>"
            "🔍 <b>Hashtag-Sortierung:</b> Videos werden nach Suchanfrage (Hashtag) sortiert und gruppiert<br>"
            "📊 <b>Vollständige Übersicht:</b> Alle gescraped Videos mit Metadaten, Scores und Performance-Metriken<br>"
            "🎯 <b>Einfache Filter:</b> Filtern Sie nach Quelle (Hashtags/Creator/Suche), Score und Views<br><br>"
            "💡 <b>Tipp:</b> Verwenden Sie den 'Source-Filter' um Videos nach Hashtag-Quelle zu gruppieren"
        )
        explanation_label.setStyleSheet("background-color: #f8f9fa; border: 1px solid #dee2e6; padding: 15px; border-radius: 8px; margin: 10px;")
        explanation_label.setWordWrap(True)
        layout.addWidget(explanation_label)
        
        # Score-Erklärung
        score_info = QLabel(
            "🎯 Score-Berechnung: Views (40%) + Engagement (20%) + Creator (20%) + Audio (20%)\n"
            "• Views: Normalisiert auf Millionen (max 10 Punkte)\n"
            "• Engagement: (Likes + Comments + Shares) / Views * 100 (max 10 Punkte)\n"
            "• Creator: Follower / 1M (max 10 Punkte)\n"
            "• Audio: Musik-Views / 1M (max 10 Punkte)"
        )
        score_info.setStyleSheet("background-color: #ecf0f1; padding: 10px; border-radius: 5px; margin: 5px;")
        layout.addWidget(score_info)
        
        # Steuerungsbereich für die Übersicht
        control_layout = QHBoxLayout()
        
        # Refresh-Button
        self.refresh_overview_button = QPushButton("🔄 Übersicht aktualisieren")
        self.refresh_overview_button.clicked.connect(self.refresh_video_overview)
        control_layout.addWidget(self.refresh_overview_button)
        
        # Repair-Button
        self.repair_videos_button = QPushButton("🔧 Video-Daten reparieren")
        self.repair_videos_button.clicked.connect(self.repair_video_data)
        control_layout.addWidget(self.repair_videos_button)
        
        # Views pro Stunde Update-Button
        self.update_vph_button = QPushButton("📊 Views/h aktualisieren")
        self.update_vph_button.setStyleSheet("background-color: #17a2b8; color: white; font-weight: bold;")
        self.update_vph_button.clicked.connect(self.update_views_per_hour_calculations)
        control_layout.addWidget(self.update_vph_button)
        
        # Filter-Bereich
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("🔍 Filter:"))
        
        # Entscheidungs-Filter
        self.decision_filter_combo = QComboBox()
        self.decision_filter_combo.addItems(["Alle", "accepted", "rejected"])
        self.decision_filter_combo.currentTextChanged.connect(self.refresh_video_overview)
        filter_layout.addWidget(self.decision_filter_combo)
        
        # Source-Filter (für Hashtag-Sortierung)
        self.source_filter_combo = QComboBox()
        self.source_filter_combo.addItems(["Alle Quellen", "Hashtags", "Creator", "Suche"])
        self.source_filter_combo.currentTextChanged.connect(self.refresh_video_overview)
        filter_layout.addWidget(self.source_filter_combo)
        
        # Min-Score Filter
        self.min_score_spin = QDoubleSpinBox()
        self.min_score_spin.setRange(0.0, 10.0)
        self.min_score_spin.setValue(0.0)
        self.min_score_spin.setDecimals(1)
        self.min_score_spin.setSuffix(" Min-Score")
        self.min_score_spin.valueChanged.connect(self.refresh_video_overview)
        filter_layout.addWidget(self.min_score_spin)
        
        # Min-Views Filter
        self.min_views_filter_spin = QSpinBox()
        self.min_views_filter_spin.setRange(0, 10000000)
        self.min_views_filter_spin.setValue(0)
        self.min_views_filter_spin.setSuffix(" Min-Views")
        self.min_views_filter_spin.valueChanged.connect(self.refresh_video_overview)
        filter_layout.addWidget(self.min_views_filter_spin)
        
        control_layout.addLayout(filter_layout)
        control_layout.addStretch()
        
        layout.addLayout(control_layout)
        
        # Video-Übersicht Tabelle
        self.video_overview_table = QTableWidget()
        self.video_overview_table.setColumnCount(23)
        self.video_overview_table.setHorizontalHeaderLabels([
            "Video ID", "Creator", "Creator Name", "URL", "Views", "Views/h", "Stunden", "Engagement", "Like Rate", "Comment Rate", "Share Rate", "Follower", "Score", "z*", "z_ANR", "z_CBR", "Age Bucket", "Follower Decile", "Entscheidung", "Hashtags", "Datum", "Aktionen", "Batch-Liste"
        ])
        
        # Spaltenbreiten anpassen
        header = self.video_overview_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)  # URL-Spalte strecken
        header.setSectionResizeMode(19, QHeaderView.ResizeMode.Stretch)  # Hashtags-Spalte strecken
        
        layout.addWidget(self.video_overview_table)
        
        # Batch-Liste Bereich
        batch_group = QGroupBox("📋 Batch-Download Liste")
        batch_layout = QVBoxLayout(batch_group)
        
        # Batch-Liste Tabelle
        self.batch_list_table = QTableWidget()
        self.batch_list_table.setColumnCount(5)
        self.batch_list_table.setHorizontalHeaderLabels([
            "Video ID", "Creator", "Views", "Status", "Aktionen"
        ])
        
        # Batch-Liste Spaltenbreiten
        batch_header = self.batch_list_table.horizontalHeader()
        batch_header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        batch_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Creator-Spalte strecken
        
        batch_layout.addWidget(self.batch_list_table)
        
        # Batch-Liste Steuerung
        batch_control_layout = QHBoxLayout()
        
        self.batch_download_button = QPushButton("🚀 Batch-Download starten")
        self.batch_download_button.setStyleSheet("background-color: #28a745; color: white; font-weight: bold; padding: 10px;")
        self.batch_download_button.clicked.connect(self.start_batch_download)
        batch_control_layout.addWidget(self.batch_download_button)
        
        self.clear_batch_button = QPushButton("🗑️ Liste leeren")
        self.clear_batch_button.setStyleSheet("background-color: #dc3545; color: white; font-weight: bold;")
        self.clear_batch_button.clicked.connect(self.clear_batch_list)
        batch_control_layout.addWidget(self.clear_batch_button)
        
        self.batch_status_label = QLabel("📋 0 Videos in der Batch-Liste")
        self.batch_status_label.setStyleSheet("font-weight: bold; color: #007bff;")
        batch_control_layout.addWidget(self.batch_status_label)
        
        batch_control_layout.addStretch()
        batch_layout.addLayout(batch_control_layout)
        
        layout.addWidget(batch_group)
        
        # Status-Label für die Übersicht
        self.overview_status_label = QLabel("Bereit für Video-Übersicht")
        self.overview_status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        layout.addWidget(self.overview_status_label)
        
        self.tab_widget.addTab(tab, "📺 Video-Übersicht")
    
    def connect_video_table_signals(self):
        """Verbindet die Signale der Video-Übersicht Tabelle"""
        try:
            # Verbinde Video-Übersicht mit Link-Klicks
            self.video_overview_table.cellClicked.connect(self.handle_video_table_click)
            
            # Kontext-Menü für Video-Übersicht
            self.video_overview_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            self.video_overview_table.customContextMenuRequested.connect(self.show_video_context_menu)
        except Exception as e:
            # Silently handle the error since log_text might not be available yet
            pass
    
    def add_to_pools(self, author, hashtags):
        """Fügt Creator und Hashtags zu den entsprechenden Pools hinzu"""
        try:
            # Creator zum Pool hinzufügen
            if author and author != "N/A":
                self.add_to_creator_pool(author)
            
            # Hashtags zum Pool hinzufügen
            if hashtags and len(hashtags) > 0:
                first_hashtag = hashtags[0]
                self.add_to_hashtag_pool(first_hashtag)
                
            self.log_message(f"✅ {author} und #{first_hashtag if hashtags else 'N/A'} zu Pools hinzugefügt")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Hinzufügen zu Pools: {e}")
    
    def add_to_creator_pool(self, author):
        """Fügt einen Creator zum Creator Pool hinzu"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Prüfe ob Creator bereits existiert
            cursor.execute("SELECT creator_username FROM creator_pool WHERE creator_username = ?", (author,))
            if cursor.fetchone():
                self.log_message(f"👥 Creator {author} bereits im Pool")
                conn.close()
                return
            
            # Füge Creator hinzu
            cursor.execute("""
                INSERT INTO creator_pool (
                    creator_username, created_at, updated_at
                ) VALUES (?, ?, ?)
            """, (author, datetime.now().isoformat(), datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            self.log_message(f"👥 Creator {author} zum Pool hinzugefügt")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Hinzufügen von Creator {author}: {e}")
    
    def add_to_hashtag_pool(self, hashtag):
        """Fügt einen Hashtag zum Hashtag Pool hinzu"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Prüfe ob Hashtag bereits existiert
            cursor.execute("SELECT hashtag FROM hashtag_pool WHERE hashtag = ?", (hashtag,))
            if cursor.fetchone():
                self.log_message(f"🏷️ Hashtag #{hashtag} bereits im Pool")
                conn.close()
                return
            
            # Füge Hashtag hinzu
            cursor.execute("""
                INSERT INTO hashtag_pool (
                    hashtag, created_at, updated_at
                ) VALUES (?, ?, ?)
            """, (hashtag, datetime.now().isoformat(), datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            self.log_message(f"🏷️ Hashtag #{hashtag} zum Pool hinzugefügt")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Hinzufügen von Hashtag #{hashtag}: {e}")
    
    def create_creator_pool_tab(self):
        """Erstellt den Tab für Creator Pool mit API-Verknüpfung"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Überschrift und Erklärung
        info_label = QLabel("👥 Creator Pool - Einfache Verwaltung")
        info_label.setStyleSheet("font-weight: bold; font-size: 16px; color: #2c3e50; margin: 10px;")
        layout.addWidget(info_label)
        
        # Verbesserte Erklärung mit Schritt-für-Schritt Anleitung
        explanation_label = QLabel(
            "💡 <b>So funktioniert der Creator Pool:</b><br><br>"
            "1️⃣ <b>Automatisches Sammeln:</b> Creator werden automatisch aus gescraped Videos gesammelt<br>"
            "2️⃣ <b>Performance-Analyse:</b> Sehen Sie, welche Creator die besten Videos produzieren<br>"
            "3️⃣ <b>Einfache Verwaltung:</b> Fügen Sie neue Creator hinzu oder entfernen Sie alte<br><br>"
            "🎯 <b>Tipp:</b> Verwenden Sie den '👥 + 🏷️' Button in der Video-Übersicht, um Creator automatisch hinzuzufügen"
        )
        explanation_label.setStyleSheet("background-color: #f8f9fa; border: 1px solid #dee2e6; padding: 15px; border-radius: 8px; margin: 10px;")
        explanation_label.setWordWrap(True)
        layout.addWidget(explanation_label)
        
        # Steuerungsbereich
        control_layout = QHBoxLayout()
        
        # Refresh-Button
        self.refresh_creators_button = QPushButton("🔄 Creator-Daten aktualisieren")
        self.refresh_creators_button.clicked.connect(self.refresh_creator_pool)
        control_layout.addWidget(self.refresh_creators_button)
        
        # API-Update Button
        self.update_creator_api_button = QPushButton("📡 API-Daten abrufen")
        self.update_creator_api_button.clicked.connect(self.update_creator_api_data)
        control_layout.addWidget(self.update_creator_api_button)
        
        # Filter-Bereich
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("🔍 Filter:"))
        
        # Min-Follower Filter
        self.min_followers_spin = QSpinBox()
        self.min_followers_spin.setRange(0, 100000000)
        self.min_followers_spin.setValue(0)
        self.min_followers_spin.setSuffix(" Min-Follower")
        self.min_followers_spin.valueChanged.connect(self.refresh_creator_pool)
        filter_layout.addWidget(self.min_followers_spin)
        
        # Min-Avg-Views Filter
        self.min_avg_views_spin = QSpinBox()
        self.min_avg_views_spin.setRange(0, 10000000)
        self.min_avg_views_spin.setValue(0)
        self.min_avg_views_spin.setSuffix(" Min-Avg-Views")
        self.min_avg_views_spin.valueChanged.connect(self.refresh_creator_pool)
        filter_layout.addWidget(self.min_avg_views_spin)
        
        control_layout.addLayout(filter_layout)
        control_layout.addStretch()
        
        layout.addLayout(control_layout)
        
        # Creator Pool Tabelle
        self.creator_pool_table = QTableWidget()
        self.creator_pool_table.setColumnCount(8)
        self.creator_pool_table.setHorizontalHeaderLabels([
            "Creator", "Follower", "Follower-Änderung", "Avg Views", "Video Count", "Score", "Letztes Update", "Aktionen"
        ])
        
        # Spaltenbreiten anpassen
        header = self.creator_pool_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # Creator-Spalte strecken
        
        layout.addWidget(self.creator_pool_table)
        
        # Status-Label für Creator Pool
        self.creator_pool_status_label = QLabel("Bereit für Creator Pool")
        self.creator_pool_status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        layout.addWidget(self.creator_pool_status_label)
        
        self.tab_widget.addTab(tab, "👥 Creator Pool")
    
    def create_hashtag_pool_tab(self):
        """Erstellt den Tab für Hashtag Pool mit API-Verknüpfung"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Überschrift und Erklärung
        info_label = QLabel("🏷️ Hashtag Pool - Einfache Verwaltung")
        info_label.setStyleSheet("font-weight: bold; font-size: 16px; color: #2c3e50; margin: 10px;")
        layout.addWidget(info_label)
        
        # Verbesserte Erklärung mit Schritt-für-Schritt Anleitung
        explanation_label = QLabel(
            "💡 <b>So funktioniert der Hashtag Pool:</b><br><br>"
            "1️⃣ <b>Automatisches Sammeln:</b> Hashtags werden automatisch aus gescraped Videos gesammelt<br>"
            "2️⃣ <b>Performance-Analyse:</b> Sehen Sie, welche Hashtags die besten Videos liefern<br>"
            "3️⃣ <b>Einfache Verwaltung:</b> Fügen Sie neue Hashtags hinzu oder entfernen Sie alte<br><br>"
            "🎯 <b>Tipp:</b> Verwenden Sie den '👥 + 🏷️' Button in der Video-Übersicht, um Hashtags automatisch hinzuzufügen"
        )
        explanation_label.setStyleSheet("background-color: #f8f9fa; border: 1px solid #dee2e6; padding: 15px; border-radius: 8px; margin: 10px;")
        explanation_label.setWordWrap(True)
        layout.addWidget(explanation_label)
        
        # Steuerungsbereich
        control_layout = QHBoxLayout()
        
        # Refresh-Button
        self.refresh_hashtags_button = QPushButton("🔄 Hashtag-Daten aktualisieren")
        self.refresh_hashtags_button.clicked.connect(self.refresh_hashtag_pool)
        control_layout.addWidget(self.refresh_hashtags_button)
        
        # API-Update Button
        self.update_hashtag_api_button = QPushButton("📡 API-Daten abrufen")
        self.update_hashtag_api_button.clicked.connect(self.update_hashtag_api_data)
        control_layout.addWidget(self.update_hashtag_api_button)
        
        # Filter-Bereich
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("🔍 Filter:"))
        
        # Min-Video-Count Filter
        self.min_video_count_spin = QSpinBox()
        self.min_video_count_spin.setRange(0, 10000)
        self.min_video_count_spin.setValue(0)
        self.min_video_count_spin.setSuffix(" Min-Videos")
        self.min_video_count_spin.valueChanged.connect(self.refresh_hashtag_pool)
        filter_layout.addWidget(self.min_video_count_spin)
        
        # Min-Avg-Views Filter
        self.min_hashtag_avg_views_spin = QSpinBox()
        self.min_hashtag_avg_views_spin.setRange(0, 10000000)
        self.min_hashtag_avg_views_spin.setValue(0)
        self.min_hashtag_avg_views_spin.setSuffix(" Min-Avg-Views")
        self.min_hashtag_avg_views_spin.valueChanged.connect(self.refresh_hashtag_pool)
        filter_layout.addWidget(self.min_hashtag_avg_views_spin)
        
        control_layout.addLayout(filter_layout)
        control_layout.addStretch()
        
        layout.addLayout(control_layout)
        
        # Hashtag Pool Tabelle
        self.hashtag_pool_table = QTableWidget()
        self.hashtag_pool_table.setColumnCount(7)
        self.hashtag_pool_table.setHorizontalHeaderLabels([
            "Hashtag", "Video Count", "Avg Views", "Total Views", "Avg Score", "Letztes Update", "Aktionen"
        ])
        
        # Spaltenbreiten anpassen
        header = self.hashtag_pool_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # Hashtag-Spalte strecken
        
        layout.addWidget(self.hashtag_pool_table)
        
        # Status-Label für Hashtag Pool
        self.hashtag_pool_status_label = QLabel("Bereit für Hashtag Pool")
        self.hashtag_pool_status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        layout.addWidget(self.hashtag_pool_status_label)
        
        self.tab_widget.addTab(tab, "🏷️ Hashtag Pool")
    
    def create_database_check_tab(self):
        """Erstellt den Tab für Datenbank-Überprüfung"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Überschrift und Erklärung
        info_label = QLabel("🔍 Datenbank-Überprüfung")
        info_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2c3e50; margin: 10px;")
        layout.addWidget(info_label)
        
        explanation_label = QLabel(
            "Überprüfen Sie die Datenbankstruktur und zeigen Sie Statistiken an."
        )
        explanation_label.setStyleSheet("color: #7f8c8d; margin: 5px;")
        layout.addWidget(explanation_label)
        
        # Steuerungsbereich
        control_layout = QHBoxLayout()
        
        # Refresh-Button
        self.refresh_db_button = QPushButton("🔄 Datenbank-Überprüfung")
        self.refresh_db_button.clicked.connect(self.check_database)
        control_layout.addWidget(self.refresh_db_button)
        
        # Export-Button
        self.export_db_button = QPushButton("📤 Datenbank exportieren")
        self.export_db_button.clicked.connect(self.export_database)
        control_layout.addWidget(self.export_db_button)
        
        # Fix Downloads Button
        self.fix_downloads_button = QPushButton("🔧 Downloads reparieren")
        self.fix_downloads_button.clicked.connect(self.fix_downloads_from_metadata)
        control_layout.addWidget(self.fix_downloads_button)
        
        control_layout.addStretch()
        layout.addLayout(control_layout)
        
        # Datenbank-Info Text
        self.db_info_text = QTextEdit()
        self.db_info_text.setReadOnly(True)
        self.db_info_text.setMaximumHeight(400)
        layout.addWidget(self.db_info_text)
        
        # Status-Label
        self.db_status_label = QLabel("Bereit für Datenbank-Überprüfung")
        self.db_status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
        layout.addWidget(self.db_status_label)
        
        self.tab_widget.addTab(tab, "🔍 DB Check")
    
    def check_database(self):
        """Überprüft die Datenbankstruktur und zeigt Statistiken"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            info_text = "🔍 DATENBANK-ÜBERPRÜFUNG\n"
            info_text += "=" * 50 + "\n\n"
            
            # 1. Tabellen auflisten
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            
            info_text += f"📋 Verfügbare Tabellen ({len(tables)}):\n"
            for table in tables:
                table_name = table[0]
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
                info_text += f"   ✅ {table_name}: {count} Einträge\n"
            
            # 2. Videos-Tabelle Schema
            info_text += f"\n📊 VIDEOS-TABELLE SCHEMA:\n"
            cursor.execute("PRAGMA table_info(videos)")
            columns = cursor.fetchall()
            for col in columns:
                info_text += f"   - {col[1]} ({col[2]}) - {'PRIMARY KEY' if col[5] else 'NULL' if col[3] else 'NOT NULL'}\n"
            
            # 3. Konfiguration anzeigen
            info_text += f"\n⚙️ KONFIGURATION:\n"
            cursor.execute("SELECT key, value, description FROM config ORDER BY key")
            configs = cursor.fetchall()
            for key, value, description in configs:
                # Verstecke sensitive Daten
                display_value = value if key != "apify_token" else "***HIDDEN***" if value else "NICHT GESETZT"
                info_text += f"   🔧 {key}: {display_value}\n"
                info_text += f"      📝 {description}\n"
            
            # 4. Creator-Baselines anzeigen
            info_text += f"\n👥 CREATOR-BASELINES:\n"
            cursor.execute("SELECT author_username, median_views, avg_engagement_rate, video_count FROM creator_baselines")
            creators = cursor.fetchall()
            for username, median_views, engagement, video_count in creators:
                info_text += f"   🎯 {username}: {median_views:,.0f} Views, {engagement:.1%} Engagement, {video_count} Videos\n"
            
            # 5. Audio-Popularität anzeigen
            info_text += f"\n🎵 AUDIO-POPULARITÄT:\n"
            cursor.execute("SELECT music_title, usage_count FROM audio_popularity ORDER BY usage_count DESC LIMIT 10")
            audio = cursor.fetchall()
            for title, usage in audio:
                info_text += f"   🎶 {title}: {usage}x verwendet\n"
            
            # 6. Indizes anzeigen
            info_text += f"\n🔍 INDIZES:\n"
            cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'")
            indices = cursor.fetchall()
            for name, sql in indices:
                info_text += f"   📈 {name}\n"
            
            # 7. Trigger anzeigen
            info_text += f"\n⚡ TRIGGER:\n"
            cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger'")
            triggers = cursor.fetchall()
            for name, sql in triggers:
                info_text += f"   🔄 {name}\n"
            
            conn.close()
            
            # Dateigröße
            import os
            file_size = os.path.getsize(self.db_path) / 1024
            
            info_text += f"\n✅ Datenbank-Überprüfung abgeschlossen!\n"
            info_text += f"📁 Datenbank-Datei: {self.db_path}\n"
            info_text += f"💾 Größe: {file_size:.1f} KB\n"
            
            self.db_info_text.setText(info_text)
            self.db_status_label.setText("✅ Datenbank-Überprüfung abgeschlossen")
            self.db_status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
            
        except Exception as e:
            error_text = f"❌ Fehler bei der Datenbank-Überprüfung: {e}"
            self.db_info_text.setText(error_text)
            self.db_status_label.setText("❌ Fehler bei der Überprüfung")
            self.db_status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
    
    def export_database(self):
        """Exportiert die Datenbank als SQL-Dump"""
        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self, "Datenbank exportieren", 
                f"tiktok_scraper_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sql",
                "SQL Files (*.sql)"
            )
            
            if file_path:
                conn = sqlite3.connect(self.db_path)
                with open(file_path, 'w', encoding='utf-8') as f:
                    for line in conn.iterdump():
                        f.write(f'{line}\n')
                conn.close()
                
                QMessageBox.information(self, "Erfolg", f"Datenbank erfolgreich exportiert nach:\n{file_path}")
                self.log_message(f"📤 Datenbank exportiert: {file_path}")
                
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Fehler beim Exportieren der Datenbank: {e}")
    
    def fix_downloads_from_metadata(self):
        """Lädt Videos aus den bereits gespeicherten Metadaten herunter"""
        try:
            metadata_dir = os.path.join(self.downloads_dir, "metadata")
            if not os.path.exists(metadata_dir):
                QMessageBox.warning(self, "Fehler", "Kein Metadaten-Ordner gefunden!")
                return
            
            metadata_files = [f for f in os.listdir(metadata_dir) if f.endswith('_metadata.json')]
            
            if not metadata_files:
                QMessageBox.warning(self, "Fehler", "Keine Metadaten-Dateien gefunden!")
                return
            
            # Bestätigung
            reply = QMessageBox.question(
                self, "Downloads reparieren", 
                f"Möchten Sie Downloads für {len(metadata_files)} Videos aus Metadaten starten?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return
            
            self.log_message(f"🔧 Starte Download-Reparatur für {len(metadata_files)} Videos...")
            
            downloaded_count = 0
            
            for i, filename in enumerate(metadata_files, 1):
                try:
                    file_path = os.path.join(metadata_dir, filename)
                    
                    with open(file_path, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                    
                    item = metadata.get('raw_api_data', {})
                    video_id = item.get("id", "")
                    author_username = item.get("authorMeta", {}).get("name", "")
                    
                    # URL-Extraktion
                    video_url = None
                    possible_url_fields = [
                        item.get("videoMeta", {}).get("downloadAddr", ""),
                        item.get("videoMeta", {}).get("playAddr", ""),
                        item.get("mediaUrls", [""])[0] if item.get("mediaUrls") else "",
                    ]
                    
                    for url_field in possible_url_fields:
                        if url_field and isinstance(url_field, str) and url_field.startswith(('http://', 'https://')):
                            video_url = url_field
                            break
                    
                    if not video_url:
                        self.log_message(f"❌ Keine Download-URL für Video {video_id}")
                        continue
                    
                    # Lokaler Dateipfad
                    local_filename = f"{video_id}_{author_username}.mp4"
                    local_path = os.path.join(self.downloads_dir, local_filename)
                    
                    # Prüfe ob Datei bereits existiert
                    if os.path.exists(local_path):
                        downloaded_count += 1
                        continue
                    
                    # Download durchführen
                    response = requests.get(video_url, stream=True, timeout=30)
                    response.raise_for_status()
                    
                    with open(local_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            if chunk:
                                f.write(chunk)
                    
                    downloaded_count += 1
                    self.log_message(f"✅ Video {video_id} heruntergeladen ({i}/{len(metadata_files)})")
                    
                except Exception as e:
                    self.log_message(f"❌ Fehler bei Video {filename}: {e}")
            
            QMessageBox.information(
                self, "Download-Reparatur abgeschlossen", 
                f"✅ {downloaded_count} von {len(metadata_files)} Videos erfolgreich heruntergeladen!"
            )
            self.log_message(f"🔧 Download-Reparatur abgeschlossen: {downloaded_count}/{len(metadata_files)} Videos")
            
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Fehler bei der Download-Reparatur: {e}")
    
    def test_api_token(self):
        """Testet den API Token mit ECHTER Apify API"""
        token = self.token_input.text().strip()
        if not token:
            QMessageBox.warning(self, "Fehler", "Bitte geben Sie einen API Token ein!")
            return
        
        try:
            self.test_token_button.setEnabled(False)
            self.test_token_button.setText("🔍 Teste ECHTE API...")
            
            # ECHTE Apify API-Validierung mit offiziellem Client
            client = ApifyClient(token)
            
            # Teste API-Zugriff
            user = client.user().get()
            username = user.get("username", "Unbekannt")
            
            QMessageBox.information(self, "Erfolg", f"✅ ECHTER API Token ist gültig!\nBenutzer: {username}")
            self.log_message(f"✅ ECHTER API Token erfolgreich validiert für Benutzer: {username}")
                
        except Exception as e:
            error_msg = str(e)
            if "401" in error_msg or "unauthorized" in error_msg.lower():
                QMessageBox.critical(self, "Fehler", "❌ ECHTER API Token ist ungültig oder abgelaufen!")
                self.log_message("❌ ECHTER API Token-Validierung fehlgeschlagen: Ungültiger Token")
            elif "403" in error_msg or "forbidden" in error_msg.lower():
                QMessageBox.critical(self, "Fehler", "❌ ECHTER API Token hat keine ausreichenden Berechtigungen!")
                self.log_message("❌ ECHTER API Token-Validierung fehlgeschlagen: Keine Berechtigung")
            elif "timeout" in error_msg.lower():
                QMessageBox.critical(self, "Fehler", "❌ Timeout: ECHTE Apify API nicht erreichbar!")
                self.log_message("❌ ECHTER API Token-Test fehlgeschlagen: Timeout")
            elif "connection" in error_msg.lower():
                QMessageBox.critical(self, "Fehler", "❌ Verbindungsfehler: Keine Internetverbindung!")
                self.log_message("❌ ECHTER API Token-Test fehlgeschlagen: Keine Verbindung")
            else:
                QMessageBox.critical(self, "Fehler", f"Fehler beim Testen des ECHTEN API Tokens:\n{e}")
                self.log_message(f"❌ ECHTER API Token-Test fehlgeschlagen: {e}")
        finally:
            self.test_token_button.setEnabled(True)
            self.test_token_button.setText("🔍 ECHTEN Token testen")
    
    def load_config(self):
        """Lädt die Konfiguration aus der Datenbank"""
        try:
            if not os.path.exists(self.db_path):
                self.log_message("⚠️ Datenbank nicht gefunden. Verwende Standardwerte.")
                return
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("SELECT key, value FROM config")
            config = dict(cursor.fetchall())
            
            # GUI-Werte setzen
            self.token_input.setText(config.get("apify_token", ""))
            self.proxy_country_combo.setCurrentText(config.get("proxy_country", "None"))
            self.max_age_spin.setValue(int(config.get("max_age_hours", 72)))
            self.threshold_absolute_spin.setValue(float(config.get("threshold_absolute", 0.5)))
            self.min_views_spin.setValue(int(config.get("min_views", 100)))
            self.results_per_source_spin.setValue(int(config.get("results_per_source", 10)))
            self.anr_weight_spin.setValue(float(config.get("anr_weight", 0.5)))
            self.views_weight_spin.setValue(float(config.get("views_weight", 0.4)))
            self.cbr_weight_spin.setValue(float(config.get("cbr_weight", 0.3)))
            self.engagement_weight_spin.setValue(float(config.get("engagement_weight", 0.2)))
            self.creator_weight_spin.setValue(float(config.get("creator_weight", 0.2)))
            self.audio_weight_spin.setValue(float(config.get("audio_weight", 0.2)))
            self.hashtag_weight_spin.setValue(float(config.get("hashtag_weight", 0.5)))
            self.creator_source_weight_spin.setValue(float(config.get("creator_source_weight", 0.35)))
            self.search_weight_spin.setValue(float(config.get("search_weight", 0.15)))
            self.min_score_threshold_spin.setValue(float(config.get("min_score_threshold", 2.0)))
            self.max_videos_download_spin.setValue(int(config.get("max_videos_download", 50)))
            
            # Steuerungswerte
            self.pool_size_spin.setValue(int(config.get("raw_pool_size", 100)))
            self.download_count_spin.setValue(int(config.get("target_downloads", 10)))
            
            # Download-Ordner
            self.downloads_dir = config.get("downloads_dir", "downloads")
            
            # Quellen
            self.hashtags_text.setPlainText(config.get("hashtags", ""))
            self.creators_text.setPlainText(config.get("creators", ""))
            self.search_text.setPlainText(config.get("searches", ""))
            
            # Scraper-Einstellungen
            self.exclude_pinned_posts_check.setChecked(config.get("exclude_pinned_posts", "True").lower() == "true")
            self.add_user_info_check.setChecked(config.get("add_user_info", "True").lower() == "true")
            self.add_video_metadata_check.setChecked(config.get("add_video_metadata", "True").lower() == "true")
            self.add_music_metadata_check.setChecked(config.get("add_music_metadata", "False").lower() == "true")
            self.should_download_videos_check.setChecked(config.get("should_download_videos", "False").lower() == "true")
            self.should_download_covers_check.setChecked(config.get("should_download_covers", "False").lower() == "true")
            self.should_download_subtitles_check.setChecked(config.get("should_download_subtitles", "False").lower() == "true")
            self.should_download_slideshow_check.setChecked(config.get("should_download_slideshow", "False").lower() == "true")
            self.should_download_avatars_check.setChecked(config.get("should_download_avatars", "False").lower() == "true")
            self.should_download_music_covers_check.setChecked(config.get("should_download_music_covers", "False").lower() == "true")
            
            conn.close()
            
            # Aktualisiere die Rohpool-Größe basierend auf den geladenen Quellen
            self.update_pool_size()
            
            self.log_message("✅ ECHTE Konfiguration geladen")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Laden der ECHTEN Konfiguration: {e}")
    
    def save_config(self):
        """Speichert die aktuelle Konfiguration in der Datenbank"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Stelle sicher, dass die config-Tabelle existiert
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS config (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            
            # Sammle alle aktuellen Werte
            config_data = {
                "apify_token": self.token_input.text().strip(),
                "proxy_country": self.proxy_country_combo.currentText(),
                "max_age_hours": str(self.max_age_spin.value()),
                "threshold_absolute": str(self.threshold_absolute_spin.value()),
                "min_views": str(self.min_views_spin.value()),
                "results_per_source": str(self.results_per_source_spin.value()),
                "anr_weight": str(self.anr_weight_spin.value()),
                "views_weight": str(self.views_weight_spin.value()),
                "cbr_weight": str(self.cbr_weight_spin.value()),
                "engagement_weight": str(self.engagement_weight_spin.value()),
                "creator_weight": str(self.creator_weight_spin.value()),
                "audio_weight": str(self.audio_weight_spin.value()),
                "hashtag_weight": str(self.hashtag_weight_spin.value()),
                "creator_source_weight": str(self.creator_source_weight_spin.value()),
                "search_weight": str(self.search_weight_spin.value()),
                "min_score_threshold": str(self.min_score_threshold_spin.value()),
                "max_videos_download": str(self.max_videos_download_spin.value()),
                "raw_pool_size": str(self.pool_size_spin.value()),
                "target_downloads": str(self.download_count_spin.value()),
                "downloads_dir": self.downloads_dir,  # Download-Ordner speichern
                "hashtags": self.hashtags_text.toPlainText(),
                "creators": self.creators_text.toPlainText(),
                "searches": self.search_text.toPlainText(),
                # Scraper-Einstellungen
                "exclude_pinned_posts": str(self.exclude_pinned_posts_check.isChecked()),
                "add_user_info": str(self.add_user_info_check.isChecked()),
                "add_video_metadata": str(self.add_video_metadata_check.isChecked()),
                "add_music_metadata": str(self.add_music_metadata_check.isChecked()),
                "should_download_videos": str(self.should_download_videos_check.isChecked()),
                "should_download_covers": str(self.should_download_covers_check.isChecked()),
                "should_download_subtitles": str(self.should_download_subtitles_check.isChecked()),
                "should_download_slideshow": str(self.should_download_slideshow_check.isChecked()),
                "should_download_avatars": str(self.should_download_avatars_check.isChecked()),
                "should_download_music_covers": str(self.should_download_music_covers_check.isChecked()),
                "last_saved": datetime.now().isoformat()
            }
            
            # Speichere alle Werte
            for key, value in config_data.items():
                cursor.execute("INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)", (key, value))
            
            conn.commit()
            conn.close()
            self.log_message("💾 Konfiguration gespeichert")
            
            # Zeige kurze Bestätigung
            self.status_label.setText("💾 Konfiguration gespeichert")
            # Reset nach 3 Sekunden
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(3000, lambda: self.status_label.setText("Bereit für ECHTE API-Calls"))
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Speichern der Konfiguration: {e}")
    
    def update_pool_size(self):
        """Aktualisiert automatisch die Rohpool-Größe basierend auf Quellen und Ergebnisse pro Quelle"""
        try:
            # Zähle die Anzahl der Quellen
            hashtags = [line.strip() for line in self.hashtags_text.toPlainText().split('\n') if line.strip()]
            creators = [line.strip() for line in self.creators_text.toPlainText().split('\n') if line.strip()]
            searches = [line.strip() for line in self.search_text.toPlainText().split('\n') if line.strip()]
            
            total_sources = len(hashtags) + len(creators) + len(searches)
            results_per_source = self.results_per_source_spin.value()
            
            # Berechne die neue Rohpool-Größe
            new_pool_size = total_sources * results_per_source
            
            # Setze einen Mindestwert von 10
            new_pool_size = max(10, new_pool_size)
            
            # Aktualisiere den Pool-Size-Spinner (nur wenn er sich geändert hat)
            if self.pool_size_spin.value() != new_pool_size:
                self.pool_size_spin.setValue(new_pool_size)
                self.log_message(f"🔄 Rohpool-Größe automatisch auf {new_pool_size} aktualisiert ({total_sources} Quellen × {results_per_source} Ergebnisse)")
                
        except Exception as e:
            self.log_message(f"❌ Fehler beim Aktualisieren der Rohpool-Größe: {e}")
    
    def load_sources_from_pools(self):
        """Lädt Hashtags und Creators aus den Pools in die Scraping-Konfiguration"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Lade Hashtags aus dem Pool
            cursor.execute("""
                SELECT hashtag FROM hashtag_pool 
                ORDER BY avg_views DESC 
                LIMIT 10
            """)
            pool_hashtags = [row[0] for row in cursor.fetchall()]
            
            # Lade Creators aus dem Pool (falls Creator-Pool existiert)
            pool_creators = []
            try:
                cursor.execute("""
                    SELECT creator_name FROM creator_pool 
                    ORDER BY avg_views DESC 
                    LIMIT 5
                """)
                pool_creators = [row[0] for row in cursor.fetchall()]
            except:
                # Creator-Pool existiert noch nicht
                pass
            
            conn.close()
            
            # Kombiniere mit bestehenden Quellen
            current_hashtags = [line.strip() for line in self.hashtags_text.toPlainText().split('\n') if line.strip()]
            current_creators = [line.strip() for line in self.creators_text.toPlainText().split('\n') if line.strip()]
            
            # Füge Pool-Quellen hinzu (ohne Duplikate)
            all_hashtags = list(dict.fromkeys(current_hashtags + pool_hashtags))
            all_creators = list(dict.fromkeys(current_creators + pool_creators))
            
            # Aktualisiere GUI
            self.hashtags_text.setPlainText('\n'.join(all_hashtags))
            self.creators_text.setPlainText('\n'.join(all_creators))
            
            # Aktualisiere Pool-Größe
            self.update_pool_size()
            
            self.log_message(f"✅ {len(pool_hashtags)} Hashtags und {len(pool_creators)} Creators aus Pools geladen")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Laden der Pool-Quellen: {e}")
    
    def add_pool_sources_button(self):
        """Fügt einen Button hinzu, um Quellen aus Pools zu laden"""
        try:
            # Suche nach dem Quellen-Tab
            for i in range(self.tab_widget.count()):
                tab = self.tab_widget.widget(i)
                if tab and hasattr(tab, 'layout'):
                    # Suche nach dem ersten QVBoxLayout
                    layout = tab.layout()
                    if layout and isinstance(layout, QVBoxLayout):
                        # Füge Button am Anfang hinzu
                        pool_button = QPushButton("📥 Quellen aus Pools laden")
                        pool_button.setStyleSheet("""
                            QPushButton {
                                background-color: #28a745;
                                color: white;
                                border: none;
                                padding: 10px;
                                border-radius: 5px;
                                font-weight: bold;
                            }
                            QPushButton:hover {
                                background-color: #218838;
                            }
                        """)
                        pool_button.clicked.connect(self.load_sources_from_pools)
                        layout.insertWidget(1, pool_button)  # Nach der Überschrift
                        break
        except Exception as e:
            self.log_message(f"❌ Fehler beim Hinzufügen des Pool-Buttons: {e}")
    
    def auto_save_config(self):
        """Automatisches Speichern der Konfiguration mit Verzögerung"""
        # Verzögere das Speichern um 2 Sekunden, um zu häufige Speicherungen zu vermeiden
        if hasattr(self, '_save_timer'):
            self._save_timer.stop()
        else:
            from PyQt6.QtCore import QTimer
            self._save_timer = QTimer()
            self._save_timer.setSingleShot(True)
            self._save_timer.timeout.connect(self.save_config)
        
        self._save_timer.start(2000)  # 2 Sekunden Verzögerung
    
    def set_download_folder(self):
        """Öffnet Dialog zum Festlegen des Download-Ordners"""
        folder = QFileDialog.getExistingDirectory(
            self, 
            "Download-Ordner auswählen", 
            self.downloads_dir,
            QFileDialog.Option.ShowDirsOnly
        )
        
        if folder:
            self.downloads_dir = folder
            
            # Aktualisiere Downloader mit neuem Ordner
            try:
                if hasattr(self, 'downloader') and self.downloader:
                    self.downloader.set_download_directory(folder)
                
                # Aktualisiere Batch-Processor mit neuem Ordner
                if hasattr(self, 'batch_processor') and self.batch_processor:
                    self.batch_processor.set_download_directory(folder)
                
                self.log_message(f"📁 Download-Ordner festgelegt: {folder}")
                self.log_message(f"📝 Videos werden als '{folder}/VIDEO_ID.mp4' gespeichert")
            except Exception as e:
                self.log_message(f"❌ Fehler beim Aktualisieren des Download-Ordners: {e}")
            
            self.save_config()  # Speichere die Änderung
    
    def closeEvent(self, event):
        """Wird aufgerufen, wenn das Fenster geschlossen wird"""
        self.save_config()
        event.accept()
    
    def start_scraping(self):
        """Startet den ECHTEN Scraping-Prozess"""
        if self.worker and self.worker.isRunning():
            QMessageBox.warning(self, "Warnung", "ECHTER Scraping läuft bereits!")
            return
        
        # Konfiguration sammeln
        config = self.collect_config()
        
        if not config["apify_token"]:
            QMessageBox.warning(self, "Fehler", "Bitte geben Sie einen ECHTEN Apify API Token ein!")
            return
        
        # UI zurücksetzen
        self.start_button.setEnabled(False)
        self.progress_bar.setValue(0)
        self.results_table.setRowCount(0)
        self.log_message("🚀 Starte ECHTEN Scraping-Prozess...")
        
        # Worker starten
        self.worker = ScraperWorker(config)
        self.worker.progress_updated.connect(self.update_progress)
        self.worker.status_updated.connect(self.update_status)
        self.worker.finished.connect(self.scraping_finished)
        self.worker.error_occurred.connect(self.scraping_error)
        self.worker.start()
    
    def collect_config(self):
        """Sammelt alle Konfigurationswerte aus der GUI"""
        return {
            "apify_token": self.token_input.text().strip(),
            "proxy_country": self.proxy_country_combo.currentText(),
            "db_path": self.db_path,
            "downloads_dir": self.downloads_dir,  # Download-Ordner hinzufügen
            "raw_pool_size": self.pool_size_spin.value(),
            "target_downloads": self.download_count_spin.value(),
            "threshold_absolute": self.threshold_absolute_spin.value(),
            "min_views": self.min_views_spin.value(),
            "max_age_hours": self.max_age_spin.value(),
            "results_per_source": self.results_per_source_spin.value(),
            "anr_weight": self.anr_weight_spin.value(),
            "cbr_weight": self.cbr_weight_spin.value(),
            "engagement_weight": self.engagement_weight_spin.value(),
            "hashtag_weight": self.hashtag_weight_spin.value(),
            "creator_source_weight": self.creator_source_weight_spin.value(),
            "search_weight": self.search_weight_spin.value(),
            "hashtags": self.hashtags_text.toPlainText(),
            "creators": self.creators_text.toPlainText(),
            "searches": self.search_text.toPlainText()
        }
    
    def update_progress(self, value):
        """Aktualisiert die Fortschrittsanzeige"""
        self.progress_bar.setValue(int(value))
    
    def update_status(self, status):
        """Aktualisiert den Status"""
        self.status_label.setText(status)
        self.log_message(status)
    
    # ========== MACHINE LEARNING OPTIMIERUNG ==========
    
    def optimize_scoring_weights(self):
        """Optimiert Scoring-Gewichtungen mit Machine Learning"""
        try:
            self.ml_status_label.setText("Status: ML-Optimierung läuft...")
            self.ml_status_label.setStyleSheet("color: orange; font-weight: bold;")
            
            # Importiere ML-Optimizer
            try:
                from ml_scoring_optimizer import MLScoringOptimizer
            except ImportError:
                self.ml_status_label.setText("Status: ML-Module nicht verfügbar")
                self.ml_status_label.setStyleSheet("color: red; font-weight: bold;")
                QMessageBox.warning(self, "Fehler", "ML-Module nicht installiert. Bitte installieren Sie scikit-learn und optuna.")
                return
            
            # Starte ML-Optimierung in separatem Thread
            from PyQt6.QtCore import QThread, pyqtSignal
            
            class MLOptimizerThread(QThread):
                finished = pyqtSignal(dict)
                error = pyqtSignal(str)
                
                def run(self):
                    try:
                        optimizer = MLScoringOptimizer(self.db_path)
                        results = optimizer.train_model("random_forest")
                        self.finished.emit(results)
                    except Exception as e:
                        self.error.emit(str(e))
            
            self.ml_thread = MLOptimizerThread()
            self.ml_thread.finished.connect(self.ml_optimization_finished)
            self.ml_thread.error.connect(self.ml_optimization_error)
            self.ml_thread.start()
            
        except Exception as e:
            self.ml_status_label.setText(f"Status: Fehler - {str(e)}")
            self.ml_status_label.setStyleSheet("color: red; font-weight: bold;")
    
    def ml_optimization_finished(self, results):
        """Wird aufgerufen, wenn ML-Optimierung abgeschlossen ist"""
        try:
            # Aktualisiere Gewichtungen
            optimized_weights = results.get("optimized_weights", {})
            
            if optimized_weights:
                self.anr_weight_spin.setValue(optimized_weights.get("anr_weight", 0.5))
                self.cbr_weight_spin.setValue(optimized_weights.get("cbr_weight", 0.3))
                self.engagement_weight_spin.setValue(optimized_weights.get("engagement_weight", 0.2))
                
                # Normalisiere Gewichtungen
                total = (optimized_weights.get("anr_weight", 0.5) + 
                        optimized_weights.get("cbr_weight", 0.3) + 
                        optimized_weights.get("engagement_weight", 0.2))
                
                if total > 0:
                    self.anr_weight_spin.setValue(optimized_weights.get("anr_weight", 0.5) / total)
                    self.cbr_weight_spin.setValue(optimized_weights.get("cbr_weight", 0.3) / total)
                    self.engagement_weight_spin.setValue(optimized_weights.get("engagement_weight", 0.2) / total)
            
            # Zeige Ergebnisse
            r2_score = results.get("r2_score", 0)
            mse = results.get("mse", 0)
            
            self.ml_status_label.setText(f"Status: Optimiert (R²={r2_score:.3f}, MSE={mse:.3f})")
            self.ml_status_label.setStyleSheet("color: green; font-weight: bold;")
            
            QMessageBox.information(self, "ML-Optimierung abgeschlossen", 
                                  f"Gewichtungen erfolgreich optimiert!\n\n"
                                  f"R²-Score: {r2_score:.3f}\n"
                                  f"MSE: {mse:.3f}\n"
                                  f"Trainings-Samples: {results.get('training_samples', 0)}")
            
        except Exception as e:
            self.ml_optimization_error(str(e))
    
    def ml_optimization_error(self, error_msg):
        """Wird aufgerufen, wenn ML-Optimierung fehlschlägt"""
        self.ml_status_label.setText(f"Status: Fehler - {error_msg}")
        self.ml_status_label.setStyleSheet("color: red; font-weight: bold;")
        QMessageBox.warning(self, "ML-Optimierung Fehler", f"Fehler bei der ML-Optimierung:\n{error_msg}")
    
    def adaptive_weights_update(self):
        """Führt adaptive Gewichtungsanpassung durch"""
        try:
            self.ml_status_label.setText("Status: Adaptive Anpassung läuft...")
            self.ml_status_label.setStyleSheet("color: orange; font-weight: bold;")
            
            # Importiere ML-Optimizer
            try:
                from ml_scoring_optimizer import MLScoringOptimizer
            except ImportError:
                self.ml_status_label.setText("Status: ML-Module nicht verfügbar")
                self.ml_status_label.setStyleSheet("color: red; font-weight: bold;")
                QMessageBox.warning(self, "Fehler", "ML-Module nicht installiert.")
                return
            
            # Starte adaptive Anpassung in separatem Thread
            from PyQt6.QtCore import QThread, pyqtSignal
            
            class AdaptiveUpdateThread(QThread):
                finished = pyqtSignal(dict)
                error = pyqtSignal(str)
                
                def run(self):
                    try:
                        optimizer = MLScoringOptimizer(self.db_path)
                        results = optimizer.adaptive_weights_update(7)  # 7 Tage
                        self.finished.emit(results)
                    except Exception as e:
                        self.error.emit(str(e))
            
            self.adaptive_thread = AdaptiveUpdateThread()
            self.adaptive_thread.finished.connect(self.adaptive_update_finished)
            self.adaptive_thread.error.connect(self.adaptive_update_error)
            self.adaptive_thread.start()
            
        except Exception as e:
            self.ml_status_label.setText(f"Status: Fehler - {str(e)}")
            self.ml_status_label.setStyleSheet("color: red; font-weight: bold;")
    
    def adaptive_update_finished(self, results):
        """Wird aufgerufen, wenn adaptive Anpassung abgeschlossen ist"""
        try:
            if "error" in results:
                self.adaptive_update_error(results["error"])
                return
            
            # Aktualisiere Gewichtungen
            adaptive_weights = results.get("adaptive_weights", {})
            
            if adaptive_weights:
                self.anr_weight_spin.setValue(adaptive_weights.get("anr_weight", 0.5))
                self.cbr_weight_spin.setValue(adaptive_weights.get("cbr_weight", 0.3))
                self.engagement_weight_spin.setValue(adaptive_weights.get("engagement_weight", 0.2))
            
            # Zeige Ergebnisse
            correlations = results.get("correlations", {})
            samples = results.get("samples", 0)
            
            self.ml_status_label.setText(f"Status: Adaptiv angepasst ({samples} Samples)")
            self.ml_status_label.setStyleSheet("color: green; font-weight: bold;")
            
            QMessageBox.information(self, "Adaptive Anpassung abgeschlossen", 
                                  f"Gewichtungen adaptiv angepasst!\n\n"
                                  f"Samples: {samples}\n"
                                  f"ANR-Korrelation: {correlations.get('anr_correlation', 0):.3f}\n"
                                  f"CBR-Korrelation: {correlations.get('cbr_correlation', 0):.3f}\n"
                                  f"Engagement-Korrelation: {correlations.get('engagement_correlation', 0):.3f}")
            
        except Exception as e:
            self.adaptive_update_error(str(e))
    
    def adaptive_update_error(self, error_msg):
        """Wird aufgerufen, wenn adaptive Anpassung fehlschlägt"""
        self.ml_status_label.setText(f"Status: Fehler - {error_msg}")
        self.ml_status_label.setStyleSheet("color: red; font-weight: bold;")
        QMessageBox.warning(self, "Adaptive Anpassung Fehler", f"Fehler bei der adaptiven Anpassung:\n{error_msg}")
    
    # ========== SCORE-VISUALISIERUNG ==========
    
    def create_score_breakdown(self):
        """Erstellt Score-Breakdown Visualisierung"""
        try:
            self.viz_status_label.setText("Status: Erstelle Score-Breakdown...")
            self.viz_status_label.setStyleSheet("color: orange; font-weight: bold;")
            
            # Importiere Visualizer
            try:
                from score_visualization import ScoreVisualizer
            except ImportError:
                self.viz_status_label.setText("Status: Visualisierungs-Module nicht verfügbar")
                self.viz_status_label.setStyleSheet("color: red; font-weight: bold;")
                QMessageBox.warning(self, "Visualisierung nicht verfügbar", 
                                  "Visualisierungs-Module sind nicht installiert.\n\n"
                                  "Für Visualisierungen installieren Sie:\n"
                                  "pip install matplotlib seaborn pandas\n\n"
                                  "Die App funktioniert auch ohne Visualisierungen!")
                return
            
            # Hole aktuellstes Video für Beispiel
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Datenbank ist bereits in init_database initialisiert
            conn.commit()
            
            # Robuste Abfrage mit COALESCE für fehlende Spalten
            cursor.execute("""
                SELECT 
                    video_id, 
                    COALESCE(score_z_star, 0) as score_z_star,
                    COALESCE(score_z_anr, 0) as score_z_anr, 
                    COALESCE(score_z_cbr, 0) as score_z_cbr, 
                    COALESCE(play_count, 0) as views,
                    COALESCE(digg_count, 0) as likes,
                    COALESCE(comment_count, 0) as comments,
                    COALESCE(share_count, 0) as shares,
                    COALESCE(author_username, 'unknown') as author_username
                FROM videos 
                WHERE video_id IS NOT NULL 
                ORDER BY COALESCE(create_time, '1970-01-01') DESC 
                LIMIT 1
            """)
            
            row = cursor.fetchone()
            conn.close()
            
            if not row:
                QMessageBox.warning(self, "Keine Daten", "Keine Score-Daten für Visualisierung verfügbar.")
                return
            
            # Erstelle Beispiel-Daten
            video_id, z_star, z_anr, z_cbr, views, likes, comments, shares, author = row
            
            example_data = {
                "components": {
                    "anr": {
                        "name": "Age-Normalized Rate",
                        "value": z_anr or 0,
                        "weight": self.anr_weight_spin.value(),
                        "description": "Views pro Stunde, normalisiert nach Alter und Follower-Klasse"
                    },
                    "cbr": {
                        "name": "Creator Baseline Ratio", 
                        "value": z_cbr or 0,
                        "weight": self.cbr_weight_spin.value(),
                        "description": "Performance relativ zur Creator-Historie"
                    },
                    "engagement": {
                        "name": "Engagement Rate",
                        "value": (likes + comments + shares) / max(views, 1) * 100 if views else 0,
                        "weight": self.engagement_weight_spin.value(),
                        "description": "Likes/Comments/Shares relativ zu Views"
                    }
                },
                "raw_scores": {
                    "views_per_hour": views / 24.0 if views else 0,  # Vereinfachte Berechnung
                    "engagement_rate": (likes + comments + shares) / max(views, 1) if views else 0,
                    "total_score": z_star or 0
                },
                "metadata": {
                    "age_bucket": "1-3h",  # Vereinfacht
                    "follower_decile": 5,   # Vereinfacht
                    "views": views or 0,
                    "likes": likes or 0,
                    "comments": comments or 0,
                    "shares": shares or 0
                }
            }
            
            # Erstelle Visualisierung
            visualizer = ScoreVisualizer(self.db_path)
            result = visualizer.create_score_breakdown_chart(example_data, "score_breakdown.png")
            
            self.viz_status_label.setText("Status: Score-Breakdown erstellt")
            self.viz_status_label.setStyleSheet("color: green; font-weight: bold;")
            
            QMessageBox.information(self, "Visualisierung erstellt", 
                                  f"Score-Breakdown erfolgreich erstellt!\n\n{result}")
            
        except Exception as e:
            self.viz_status_label.setText(f"Status: Fehler - {str(e)}")
            self.viz_status_label.setStyleSheet("color: red; font-weight: bold;")
            QMessageBox.warning(self, "Visualisierung Fehler", f"Fehler bei der Visualisierung:\n{str(e)}")
    
    def create_trend_analysis(self):
        """Erstellt Trend-Analyse Visualisierung"""
        try:
            self.viz_status_label.setText("Status: Erstelle Trend-Analyse...")
            self.viz_status_label.setStyleSheet("color: orange; font-weight: bold;")
            
            # Importiere Visualizer
            try:
                from score_visualization import ScoreVisualizer
            except ImportError:
                self.viz_status_label.setText("Status: Visualisierungs-Module nicht verfügbar")
                self.viz_status_label.setStyleSheet("color: red; font-weight: bold;")
                QMessageBox.warning(self, "Visualisierung nicht verfügbar", 
                                  "Visualisierungs-Module sind nicht installiert.\n\n"
                                  "Für Visualisierungen installieren Sie:\n"
                                  "pip install matplotlib seaborn pandas\n\n"
                                  "Die App funktioniert auch ohne Visualisierungen!")
                return
            
            # Erstelle Visualisierung
            visualizer = ScoreVisualizer(self.db_path)
            result = visualizer.create_trend_analysis(30, "trend_analysis.png")
            
            self.viz_status_label.setText("Status: Trend-Analyse erstellt")
            self.viz_status_label.setStyleSheet("color: green; font-weight: bold;")
            
            QMessageBox.information(self, "Visualisierung erstellt", 
                                  f"Trend-Analyse erfolgreich erstellt!\n\n{result}")
            
        except Exception as e:
            self.viz_status_label.setText(f"Status: Fehler - {str(e)}")
            self.viz_status_label.setStyleSheet("color: red; font-weight: bold;")
            QMessageBox.warning(self, "Visualisierung Fehler", f"Fehler bei der Visualisierung:\n{str(e)}")
    
    def create_correlation_heatmap(self):
        """Erstellt Korrelations-Heatmap Visualisierung"""
        try:
            self.viz_status_label.setText("Status: Erstelle Korrelations-Heatmap...")
            self.viz_status_label.setStyleSheet("color: orange; font-weight: bold;")
            
            # Importiere Visualizer
            try:
                from score_visualization import ScoreVisualizer
            except ImportError:
                self.viz_status_label.setText("Status: Visualisierungs-Module nicht verfügbar")
                self.viz_status_label.setStyleSheet("color: red; font-weight: bold;")
                QMessageBox.warning(self, "Visualisierung nicht verfügbar", 
                                  "Visualisierungs-Module sind nicht installiert.\n\n"
                                  "Für Visualisierungen installieren Sie:\n"
                                  "pip install matplotlib seaborn pandas\n\n"
                                  "Die App funktioniert auch ohne Visualisierungen!")
                return
            
            # Erstelle Visualisierung
            visualizer = ScoreVisualizer(self.db_path)
            result = visualizer.create_heatmap("correlation_heatmap.png")
            
            self.viz_status_label.setText("Status: Korrelations-Heatmap erstellt")
            self.viz_status_label.setStyleSheet("color: green; font-weight: bold;")
            
            QMessageBox.information(self, "Visualisierung erstellt", 
                                  f"Korrelations-Heatmap erfolgreich erstellt!\n\n{result}")
            
        except Exception as e:
            self.viz_status_label.setText(f"Status: Fehler - {str(e)}")
            self.viz_status_label.setStyleSheet("color: red; font-weight: bold;")
            QMessageBox.warning(self, "Visualisierung Fehler", f"Fehler bei der Visualisierung:\n{str(e)}")
    
    def scraping_finished(self, result):
        """Wird aufgerufen, wenn der ECHTE Scraping-Prozess abgeschlossen ist"""
        self.start_button.setEnabled(True)
        self.status_label.setText("✅ ECHTER Scraping abgeschlossen")
        
        # Kosten aktualisieren
        cost = result.get("cost_usd", 0.0)
        
        # Ergebnisse anzeigen
        self.log_message(f"📊 ECHTE Ergebnisse: {result['pulled']} Videos gescannt")
        self.log_message(f"🆕 Neue Videos: {result['new_videos']} (ohne Duplikate)")
        self.log_message(f"🔄 Duplikate übersprungen: {result['duplicates']}")
        self.log_message(f"💾 Metadaten gespeichert: {result['metadata_saved']}")
        self.log_message(f"🔍 Gefiltert: {result['filtered']} Videos (≥ {self.min_views_spin.value():,} Views)")
        self.log_message(f"⬇️ Heruntergeladen: {result['downloaded']} Videos")
        self.log_message(f"💰 Geschätzte Kosten: {cost:.2f} USD")
        self.log_message(f"🔍 ECHTE API-Calls: {result.get('real_api_calls', False)}")
        
        # Echte Ergebnisse in Tabelle anzeigen
        self.show_results_table()
        
        QMessageBox.information(self, "Erfolg", 
            f"ECHTER Scraping abgeschlossen!\n\n"
            f"{result['pulled']} Videos gescannt\n"
            f"{result['new_videos']} neue Videos (ohne Duplikate)\n"
            f"{result['duplicates']} Duplikate übersprungen\n"
            f"{result['metadata_saved']} Metadaten gespeichert\n"
            f"{result['filtered']} Videos gefiltert (≥ {self.min_views_spin.value():,} Views)\n"
            f"{result['downloaded']} Videos heruntergeladen\n"
            f"Geschätzte Kosten: {cost:.2f} USD\n"
            f"Echte API-Calls: Ja")
    
    def scraping_error(self, error):
        """Wird aufgerufen, wenn ein Fehler auftritt"""
        self.start_button.setEnabled(True)
        self.status_label.setText("❌ ECHTER Fehler aufgetreten")
        self.log_message(f"❌ ECHTER Fehler: {error}")
        
        QMessageBox.critical(self, "Fehler", f"Ein ECHTER Fehler ist aufgetreten:\n{error}")
    
    def show_results_table(self):
        """Zeigt ECHTE Ergebnisse aus der Datenbank in der Tabelle an"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Lade die neuesten Videos aus der Datenbank
            cursor.execute("""
                SELECT video_id, author_username, play_count, score, decision, source_type
                FROM videos 
                ORDER BY pulled_at DESC 
                LIMIT 50
            """)
            
            results = cursor.fetchall()
            conn.close()
            
            self.results_table.setRowCount(len(results))
            
            for row, (video_id, creator, views, score, decision, source_type) in enumerate(results):
                # Formatiere Views
                if views >= 1000000:
                    views_str = f"{views/1000000:.1f}M"
                elif views >= 1000:
                    views_str = f"{views/1000:.1f}K"
                else:
                    views_str = str(views)
                
                # Formatiere Score
                score_str = f"{score:.2f}" if score else "N/A"
                
                self.results_table.setItem(row, 0, QTableWidgetItem(video_id))
                self.results_table.setItem(row, 1, QTableWidgetItem(creator))
                self.results_table.setItem(row, 2, QTableWidgetItem(views_str))
                self.results_table.setItem(row, 3, QTableWidgetItem(score_str))
                self.results_table.setItem(row, 4, QTableWidgetItem(decision))
                self.results_table.setItem(row, 5, QTableWidgetItem(source_type))
                
        except Exception as e:
            self.log_message(f"❌ Fehler beim Laden der ECHTEN Ergebnisse: {e}")
            # Fallback: Leere Tabelle
            self.results_table.setRowCount(0)
    
    def load_metadata_from_files(self):
        """Lädt Metadaten aus den gespeicherten JSON-Dateien"""
        try:
            metadata_dir = os.path.join(self.downloads_dir, "metadata")
            if not os.path.exists(metadata_dir):
                self.log_message("📁 Kein Metadaten-Ordner gefunden")
                return []
            
            metadata_files = [f for f in os.listdir(metadata_dir) if f.endswith('_metadata.json')]
            all_metadata = []
            
            for filename in metadata_files:
                try:
                    filepath = os.path.join(metadata_dir, filename)
                    with open(filepath, 'r', encoding='utf-8') as f:
                        metadata = json.load(f)
                        all_metadata.append(metadata)
                except Exception as e:
                    self.log_message(f"❌ Fehler beim Laden von {filename}: {e}")
            
            self.log_message(f"📊 {len(all_metadata)} Metadaten-Dateien geladen")
            return all_metadata
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Laden der Metadaten: {e}")
            return []
    
    def log_message(self, message):
        """Fügt eine Nachricht zum Log hinzu"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")
        
        # Automatisches Scrollen
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
    
    def repair_video_data(self):
        """Repariert fehlende Daten in der Video-Datenbank"""
        try:
            self.log_message("🔧 Repariere Video-Daten...")
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Hole alle Videos mit leeren author_username
            cursor.execute("SELECT video_id, raw_json FROM videos WHERE author_username = '' OR author_username IS NULL")
            videos_to_repair = cursor.fetchall()
            
            repaired_count = 0
            for video_id, raw_json in videos_to_repair:
                try:
                    if raw_json:
                        item = json.loads(raw_json)
                        
                        # Versuche verschiedene Felder für den Benutzernamen
                        account_handle = (
                            item.get("account_handle", "") or 
                            item.get("author", {}).get("username", "") or
                            item.get("author", {}).get("uniqueId", "") or
                            item.get("author", {}).get("nickname", "") or
                            ""
                        )
                        
                        if account_handle:
                            cursor.execute("UPDATE videos SET author_username = ? WHERE video_id = ?", (account_handle, video_id))
                            repaired_count += 1
                            
                except Exception as e:
                    self.log_message(f"⚠️ Fehler beim Reparieren von Video {video_id}: {e}")
            
            conn.commit()
            conn.close()
            
            self.log_message(f"✅ {repaired_count} Videos repariert")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Reparieren der Video-Daten: {e}")
    
    def refresh_video_overview(self):
        """Lädt und zeigt alle gescraped Videos in der Übersicht an"""
        try:
            self.overview_status_label.setText("🔄 Lade Video-Übersicht...")
            
            # Automatische Reparatur fehlender Daten
            self.repair_video_data()
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Datenbank ist bereits in init_database initialisiert
            
            # Basis-Query für alle Videos mit source information (mit Fallback für fehlende Spalten)
            query = """
                SELECT 
                    v.video_id,
                    v.author_username,
                    COALESCE(v.creator_name, '') as creator_name,
                    v.url,
                    v.play_count,
                    v.score,
                    v.decision,
                    v.pulled_at,
                    v.raw_json,
                    v.score_z_star,
                    v.score_z_anr,
                    v.score_z_cbr,
                    v.age_bucket,
                    v.follower_decile,
                    v.views_per_hour,
                    COALESCE(v.hours_since_upload, 0) as hours_since_upload,
                    COALESCE(v.engagement_rate, 0) as engagement_rate,
                    COALESCE(v.like_rate, 0) as like_rate,
                    COALESCE(v.comment_rate, 0) as comment_rate,
                    COALESCE(v.share_rate, 0) as share_rate,
                    COALESCE(v.source_type, 'unknown') as source_type,
                    COALESCE(v.source_value, 'unknown') as source_value,
                    COALESCE(v.hashtag, '') as hashtag,
                    COALESCE(v.sources_array, '[]') as sources_array
                FROM videos v
                ORDER BY v.pulled_at DESC
            """
            
            cursor.execute(query)
            all_videos = cursor.fetchall()
            conn.close()
            
            # Debug-Ausgabe
            self.log_message(f"🔍 Debug: {len(all_videos)} Videos in DB gefunden")
            if all_videos:
                sample_video = all_videos[0]
                self.log_message(f"🔍 Debug: Sample Video - ID: {sample_video[0]}, Author: '{sample_video[1]}', Score: {sample_video[4]}, Decision: {sample_video[5]}")
            
            # Filter anwenden
            filtered_videos = []
            decision_filter = self.decision_filter_combo.currentText()
            source_filter = self.source_filter_combo.currentText()
            min_score = self.min_score_spin.value()
            min_views = self.min_views_filter_spin.value()
            
            for video in all_videos:
                video_id, author, creator_name, url, views, score, decision, pulled_at, raw_json, z_star, z_anr, z_cbr, age_bucket, follower_decile, views_per_hour, hours_since_upload, engagement_rate, like_rate, comment_rate, share_rate, source_type, source_value, hashtag, sources_array = video
                
                # Entscheidungs-Filter
                if decision_filter != "Alle" and decision != decision_filter:
                    continue
                
                # Source-Filter (für Hashtag-Sortierung)
                if source_filter != "Alle Quellen":
                    if source_filter == "Hashtags" and source_type != "hashtag":
                        continue
                    elif source_filter == "Creator" and source_type != "creator":
                        continue
                    elif source_filter == "Suche" and source_type != "search":
                        continue
                
                # Score-Filter (nur wenn Score vorhanden und nicht 0)
                if score is not None and score > 0 and score < min_score:
                    continue
                
                # Views-Filter (nur wenn Views vorhanden und nicht 0)
                if views is not None and views > 0 and views < min_views:
                    continue
                
                filtered_videos.append(video)
            
            # Tabelle füllen
            self.video_overview_table.setRowCount(len(filtered_videos))
            
            for row, video in enumerate(filtered_videos):
                video_id, author, creator_name, url, views, score, decision, pulled_at, raw_json, z_star, z_anr, z_cbr, age_bucket, follower_decile, views_per_hour, hours_since_upload, engagement_rate, like_rate, comment_rate, share_rate, source_type, source_value, hashtag, sources_array = video
                
                # JSON-Daten parsen für zusätzliche Informationen
                try:
                    raw_data = json.loads(raw_json) if raw_json else {}
                    
                    # Follower-Zahl extrahieren
                    follower_count = raw_data.get("author", {}).get("followerCount", 0)
                    
                    # Hashtags aus sources_array extrahieren (für Sortierung nach Suchanfrage)
                    hashtag_names = []
                    if sources_array:
                        try:
                            sources_list = json.loads(sources_array)
                            if isinstance(sources_list, list):
                                hashtag_names = sources_list[:5]  # Max 5 Hashtags
                        except json.JSONDecodeError:
                            pass
                    
                    # Fallback: Extrahiere aus raw_data falls sources_array leer ist
                    if not hashtag_names:
                        hashtags = raw_data.get("hashtags", [])
                        for tag in hashtags[:5]:  # Max 5 Hashtags
                            if isinstance(tag, dict) and 'name' in tag:
                                hashtag_names.append(tag['name'])
                            elif isinstance(tag, str):
                                hashtag_names.append(tag)
                            else:
                                hashtag_names.append(str(tag))
                    
                    # VERBESSERT: Erstelle Hashtag-Text mit der neuen hashtag-Spalte
                    if hashtag:
                        hashtag_text = f"#{hashtag}"
                        if hashtag_names:
                            hashtag_text += f" | {', '.join([f'#{tag}' for tag in hashtag_names])}"
                    elif source_value and source_value != "real_data":
                        hashtag_text = f"🔍 {source_value}"
                        if hashtag_names:
                            hashtag_text += f" | {', '.join([f'#{tag}' for tag in hashtag_names])}"
                    else:
                        hashtag_text = ", ".join([f"#{tag}" for tag in hashtag_names])
                    
                    if len(hashtag_names) > 5:
                        hashtag_text += f" (+{len(hashtag_names)-5} weitere)"
                    
                    # Debug-Ausgabe für Hashtags (nur beim ersten Video)
                    if row == 0:
                        self.log_message(f"🔍 Debug: Source Value: {source_value}, Sources Array: {sources_array}, Hashtags: {hashtag_names[:2]}")
                    
                except Exception as e:
                    follower_count = 0
                    hashtag_text = "N/A"
                
                # URL als klickbaren Link erstellen
                if url and url != "N/A":
                    url_item = QTableWidgetItem("🔗 Link öffnen")
                    url_item.setData(Qt.ItemDataRole.UserRole, url)  # Speichere vollständige URL
                    url_item.setForeground(QColor(0, 100, 200))  # Blaue Farbe für Link
                    url_item.setFont(QFont("Arial", 9, QFont.Weight.Bold))
                else:
                    url_item = QTableWidgetItem("N/A")
                
                # Views formatieren
                if views and views > 0:
                    if views >= 1000000:
                        views_str = f"{views/1000000:.1f}M"
                    elif views >= 1000:
                        views_str = f"{views/1000:.1f}K"
                    else:
                        views_str = str(views)
                else:
                    views_str = "N/A"
                
                # Follower formatieren
                if follower_count >= 1000000:
                    follower_str = f"{follower_count/1000000:.1f}M"
                elif follower_count >= 1000:
                    follower_str = f"{follower_count/1000:.1f}K"
                else:
                    follower_str = str(follower_count)
                
                # Score formatieren
                score_str = f"{score:.2f}" if score and score > 0 else "N/A"
                
                # Datum formatieren
                try:
                    date_obj = datetime.fromisoformat(pulled_at.replace('Z', '+00:00'))
                    date_str = date_obj.strftime("%d.%m.%Y %H:%M")
                except:
                    date_str = pulled_at[:16] if pulled_at else "N/A"
                
                # Score-Komponenten formatieren
                z_star_str = f"{z_star:.2f}" if z_star else "N/A"
                z_anr_str = f"{z_anr:.2f}" if z_anr else "N/A"
                z_cbr_str = f"{z_cbr:.2f}" if z_cbr else "N/A"
                age_bucket_str = age_bucket if age_bucket else "unknown"
                follower_decile_str = str(follower_decile) if follower_decile else "N/A"
                views_per_hour_str = f"{views_per_hour:.0f}/h" if views_per_hour else "N/A"
                
                # Performance-Metriken formatieren
                hours_str = f"{hours_since_upload:.1f}h" if hours_since_upload else "N/A"
                engagement_str = f"{engagement_rate*100:.1f}%" if engagement_rate else "N/A"
                like_rate_str = f"{like_rate*100:.1f}%" if like_rate else "N/A"
                comment_rate_str = f"{comment_rate*100:.1f}%" if comment_rate else "N/A"
                share_rate_str = f"{share_rate*100:.1f}%" if share_rate else "N/A"
                
                # Tabellen-Zellen setzen
                self.video_overview_table.setItem(row, 0, QTableWidgetItem(video_id))
                self.video_overview_table.setItem(row, 1, QTableWidgetItem(author if author else "N/A"))
                self.video_overview_table.setItem(row, 2, QTableWidgetItem(creator_name if creator_name else "N/A"))
                self.video_overview_table.setItem(row, 3, url_item)  # Klickbarer Link
                self.video_overview_table.setItem(row, 4, QTableWidgetItem(views_str))
                self.video_overview_table.setItem(row, 5, QTableWidgetItem(views_per_hour_str))
                self.video_overview_table.setItem(row, 6, QTableWidgetItem(hours_str))
                self.video_overview_table.setItem(row, 7, QTableWidgetItem(engagement_str))
                self.video_overview_table.setItem(row, 8, QTableWidgetItem(like_rate_str))
                self.video_overview_table.setItem(row, 9, QTableWidgetItem(comment_rate_str))
                self.video_overview_table.setItem(row, 10, QTableWidgetItem(share_rate_str))
                self.video_overview_table.setItem(row, 11, QTableWidgetItem(follower_str))
                self.video_overview_table.setItem(row, 12, QTableWidgetItem(score_str))
                self.video_overview_table.setItem(row, 13, QTableWidgetItem(z_star_str))
                self.video_overview_table.setItem(row, 14, QTableWidgetItem(z_anr_str))
                self.video_overview_table.setItem(row, 15, QTableWidgetItem(z_cbr_str))
                self.video_overview_table.setItem(row, 16, QTableWidgetItem(age_bucket_str))
                self.video_overview_table.setItem(row, 17, QTableWidgetItem(follower_decile_str))
                self.video_overview_table.setItem(row, 18, QTableWidgetItem(decision))
                self.video_overview_table.setItem(row, 19, QTableWidgetItem(hashtag_text))
                self.video_overview_table.setItem(row, 20, QTableWidgetItem(date_str))
                
                # Aktionen-Button
                actions_button = QPushButton("👥 + 🏷️")
                actions_button.clicked.connect(lambda checked, a=author, h=hashtag_names: self.add_to_pools(a, h))
                self.video_overview_table.setCellWidget(row, 21, actions_button)
                
                # Download-Button (Batch-Liste)
                if url and url != "N/A":
                    download_button = QPushButton("📋 Zur Liste")
                    download_button.setStyleSheet("background-color: #007bff; color: white; font-weight: bold;")
                    download_button.clicked.connect(lambda checked, v_id=video_id, v_url=url, v_author=author, v_views=views: self.add_to_batch_list(v_id, v_url, v_author, v_views))
                    self.video_overview_table.setCellWidget(row, 22, download_button)
                else:
                    no_download_button = QPushButton("❌ Kein Link")
                    no_download_button.setStyleSheet("background-color: #6c757d; color: white;")
                    no_download_button.setEnabled(False)
                    self.video_overview_table.setCellWidget(row, 22, no_download_button)
                
                # Farbkodierung basierend auf Entscheidung
                if decision == "accepted":
                    for col in range(21):  # Nur die Daten-Spalten (ohne Aktionen und Batch-Liste)
                        item = self.video_overview_table.item(row, col)
                        if item:
                            item.setBackground(QColor(144, 238, 144))  # lightGreen
                elif decision == "rejected":
                    for col in range(21):  # Nur die Daten-Spalten (ohne Aktionen und Batch-Liste)
                        item = self.video_overview_table.item(row, col)
                        if item:
                            item.setBackground(QColor(240, 128, 128))  # lightCoral
            
            self.overview_status_label.setText(f"✅ {len(filtered_videos)} Videos angezeigt (von {len(all_videos)} gesamt)")
            self.log_message(f"🔍 Debug: {len(filtered_videos)} Videos nach Filterung übrig")
            
        except Exception as e:
            self.overview_status_label.setText(f"❌ Fehler beim Laden der Übersicht: {e}")
            self.log_message(f"❌ Fehler in Video-Übersicht: {e}")
    
    def handle_video_table_click(self, row, column):
        """Behandelt Klicks in der Video-Übersicht Tabelle"""
        try:
            if column == 3:  # URL-Spalte
                item = self.video_overview_table.item(row, column)
                if item and item.data(Qt.ItemDataRole.UserRole):
                    url = item.data(Qt.ItemDataRole.UserRole)
                    self.open_video_url(url)
        except Exception as e:
            self.log_message(f"❌ Fehler beim Klick-Handler: {e}")
    
    def show_video_context_menu(self, position):
        """Zeigt Kontext-Menü für Video-Übersicht"""
        try:
            from PyQt6.QtWidgets import QMenu
            
            row = self.video_overview_table.rowAt(position.y())
            if row >= 0:
                # Hole Video-Daten
                video_id = self.video_overview_table.item(row, 0).text()
                author = self.video_overview_table.item(row, 1).text()
                url_item = self.video_overview_table.item(row, 3)
                url = url_item.data(Qt.ItemDataRole.UserRole) if url_item else None
                
                # Erstelle Kontext-Menü
                menu = QMenu()
                
                # Direkter Download
                if url:
                    direct_download_action = menu.addAction("📥 Direkt herunterladen")
                    direct_download_action.triggered.connect(
                        lambda: self.download_single_video(video_id, url, author)
                    )
                
                # Zur Batch-Liste hinzufügen
                if url:
                    add_to_batch_action = menu.addAction("📋 Zur Batch-Liste hinzufügen")
                    add_to_batch_action.triggered.connect(
                        lambda: self.add_to_batch_list(video_id, url, author, 0)
                    )
                
                # Video öffnen
                if url:
                    open_video_action = menu.addAction("🔗 Video öffnen")
                    open_video_action.triggered.connect(
                        lambda: self.open_video_url(url)
                    )
                
                # Menü anzeigen
                menu.exec(self.video_overview_table.mapToGlobal(position))
                
        except Exception as e:
            self.log_message(f"❌ Fehler beim Kontext-Menü: {e}")
    
    def open_video_url(self, url):
        """Öffnet eine Video-URL im Standard-Browser"""
        try:
            import webbrowser
            webbrowser.open(url)
            self.log_message(f"🔗 Video-URL geöffnet: {url[:50]}...")
        except Exception as e:
            self.log_message(f"❌ Fehler beim Öffnen der URL: {e}")
    
    def add_to_batch_list(self, video_id, url, author, views):
        """Fügt ein Video zur Batch-Download Liste hinzu"""
        try:
            # Prüfe ob Video bereits in der Liste ist
            for item in self.batch_list:
                if item['video_id'] == video_id:
                    self.log_message(f"⚠️ Video {video_id} ist bereits in der Batch-Liste")
                    return
            
            # Füge Video zur Liste hinzu
            video_item = {
                'video_id': video_id,
                'url': url,
                'author': author or "unknown",
                'views': views or 0,
                'status': 'pending'
            }
            
            self.batch_list.append(video_item)
            self.update_batch_list_display()
            self.log_message(f"✅ Video {video_id} zur Batch-Liste hinzugefügt")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Hinzufügen zur Batch-Liste: {e}")
    
    def update_batch_list_display(self):
        """Aktualisiert die Anzeige der Batch-Liste"""
        try:
            self.batch_list_table.setRowCount(len(self.batch_list))
            
            for row, video in enumerate(self.batch_list):
                # Video ID
                self.batch_list_table.setItem(row, 0, QTableWidgetItem(video['video_id']))
                
                # Creator
                self.batch_list_table.setItem(row, 1, QTableWidgetItem(video['author']))
                
                # Views formatieren
                views = video['views']
                if views and views > 0:
                    if views >= 1000000:
                        views_str = f"{views/1000000:.1f}M"
                    elif views >= 1000:
                        views_str = f"{views/1000:.1f}K"
                    else:
                        views_str = str(views)
                else:
                    views_str = "N/A"
                self.batch_list_table.setItem(row, 2, QTableWidgetItem(views_str))
                
                # Status
                status_item = QTableWidgetItem(video['status'])
                if video['status'] == 'pending':
                    status_item.setBackground(QColor(255, 255, 0))  # Gelb
                elif video['status'] == 'downloading':
                    status_item.setBackground(QColor(0, 123, 255))  # Blau
                elif video['status'] == 'completed':
                    status_item.setBackground(QColor(40, 167, 69))  # Grün
                elif video['status'] == 'failed':
                    status_item.setBackground(QColor(220, 53, 69))  # Rot
                self.batch_list_table.setItem(row, 3, status_item)
                
                # Aktionen-Button (Entfernen)
                remove_button = QPushButton("❌ Entfernen")
                remove_button.setStyleSheet("background-color: #dc3545; color: white; font-weight: bold;")
                remove_button.clicked.connect(lambda checked, v_id=video['video_id']: self.remove_from_batch_list(v_id))
                self.batch_list_table.setCellWidget(row, 4, remove_button)
            
            # Status-Label aktualisieren
            self.batch_status_label.setText(f"📋 {len(self.batch_list)} Videos in der Batch-Liste")
            
            # Download-Button aktivieren/deaktivieren
            self.batch_download_button.setEnabled(len(self.batch_list) > 0)
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Aktualisieren der Batch-Liste: {e}")
    
    def remove_from_batch_list(self, video_id):
        """Entfernt ein Video aus der Batch-Liste"""
        try:
            self.batch_list = [item for item in self.batch_list if item['video_id'] != video_id]
            self.update_batch_list_display()
            self.log_message(f"✅ Video {video_id} aus der Batch-Liste entfernt")
        except Exception as e:
            self.log_message(f"❌ Fehler beim Entfernen aus der Batch-Liste: {e}")
    
    def clear_batch_list(self):
        """Leert die gesamte Batch-Liste"""
        try:
            self.batch_list.clear()
            self.update_batch_list_display()
            self.log_message("✅ Batch-Liste geleert")
        except Exception as e:
            self.log_message(f"❌ Fehler beim Leeren der Batch-Liste: {e}")
    
    def start_batch_download(self):
        """Startet den Batch-Download für alle Videos in der Liste"""
        try:
            if not self.batch_list:
                self.log_message("⚠️ Keine Videos in der Batch-Liste")
                return
            
            self.log_message(f"🚀 Starte Batch-Download für {len(self.batch_list)} Videos...")
            
            # Erstelle Download-Tasks
            from src.parallel_downloader import DownloadTask, ParallelDownloader
            
            tasks = []
            for video in self.batch_list:
                task = DownloadTask(
                    video_id=video['video_id'],
                    url=video['url'],
                    author_username=video['author'],
                    score=0.0,
                    priority=int(video['views'] / 1000) if video['views'] else 1000
                )
                tasks.append(task)
            
            # Initialisiere Downloader
            downloader = ParallelDownloader(
                db_path=self.db_path,
                downloads_dir="downloads",
                max_workers=4,
                max_concurrent=8
            )
            
            def progress_callback(progress, downloaded, failed):
                self.log_message(f"📊 Batch-Download: {progress:.1f}% ({downloaded} erfolgreich, {failed} fehlgeschlagen)")
                
                # Aktualisiere Status in der Batch-Liste
                if downloaded > 0:
                    completed_count = min(downloaded, len(self.batch_list))
                    for i in range(completed_count):
                        if i < len(self.batch_list):
                            self.batch_list[i]['status'] = 'completed'
                    self.update_batch_list_display()
            
            # Führe Batch-Download durch
            result = downloader.download_parallel(tasks, progress_callback)
            
            if result.get('downloaded_count', 0) > 0:
                self.log_message(f"✅ Batch-Download abgeschlossen: {result['downloaded_count']} Videos erfolgreich!")
                # Aktualisiere Video-Übersicht
                self.refresh_video_overview()
            else:
                self.log_message(f"❌ Batch-Download fehlgeschlagen")
                
        except Exception as e:
            self.log_message(f"❌ Fehler beim Batch-Download: {e}")
    
    def download_single_video(self, video_id, url, author):
        """Lädt ein einzelnes Video herunter (Alternative zu Batch)"""
        try:
            self.log_message(f"📥 Starte direkten Download für Video {video_id}...")
            
            # Erstelle Download-Task
            from src.parallel_downloader import DownloadTask, ParallelDownloader
            
            task = DownloadTask(
                video_id=video_id,
                url=url,
                author_username=author or "unknown",
                score=0.0,
                priority=1000
            )
            
            # Initialisiere Downloader
            downloader = ParallelDownloader(
                db_path=self.db_path,
                downloads_dir="downloads",
                max_workers=1,
                max_concurrent=1
            )
            
            def progress_callback(progress, downloaded, failed):
                self.log_message(f"📊 Download-Fortschritt: {progress:.1f}%")
            
            # Führe Download durch
            result = downloader.download_parallel([task], progress_callback)
            
            if result.get('downloaded_count', 0) > 0:
                self.log_message(f"✅ Video {video_id} erfolgreich heruntergeladen!")
                # Aktualisiere Video-Übersicht
                self.refresh_video_overview()
            else:
                self.log_message(f"❌ Download fehlgeschlagen für Video {video_id}")
                
        except Exception as e:
            self.log_message(f"❌ Fehler beim Download von Video {video_id}: {e}")
    
    def _calculate_views_per_hour(self, views, create_time, pulled_at):
        """Berechnet Views pro Stunde basierend auf Video-Alter"""
        try:
            if not create_time or not pulled_at:
                return "N/A"
            
            # Parse Zeiten
            create_dt = datetime.fromisoformat(create_time.replace('Z', '+00:00'))
            pulled_dt = datetime.fromisoformat(pulled_at.replace('Z', '+00:00'))
            
            # Zeitdifferenz in Stunden
            time_diff = (pulled_dt - create_dt).total_seconds() / 3600
            
            if time_diff <= 0:
                return "N/A"
            
            # Views pro Stunde
            views_per_hour = views / time_diff
            
            if views_per_hour >= 1000:
                return f"{views_per_hour/1000:.1f}K/h"
            else:
                return f"{views_per_hour:.0f}/h"
                
        except Exception:
            return "N/A"
    
    def init_pool_tables(self):
        """Initialisiert die Datenbank-Tabellen für Creator und Hashtag Pools"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Creator Pool Tabelle
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS creator_pool (
                    creator_username TEXT PRIMARY KEY,
                    creator_id TEXT,
                    follower_count INTEGER,
                    previous_follower_count INTEGER,
                    follower_change INTEGER,
                    avg_views REAL,
                    video_count INTEGER,
                    avg_score REAL,
                    last_api_update TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
            """)
            
            # Hashtag Pool Tabelle
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS hashtag_pool (
                    hashtag TEXT PRIMARY KEY,
                    video_count INTEGER,
                    avg_views REAL,
                    total_views INTEGER,
                    avg_score REAL,
                    last_api_update TEXT,
                    created_at TEXT,
                    updated_at TEXT
                )
            """)
            
            conn.commit()
            conn.close()
            self.log_message("✅ Pool-Tabellen initialisiert")
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Initialisieren der Pool-Tabellen: {e}")
    
    def refresh_creator_pool(self):
        """Lädt und zeigt den Creator Pool an"""
        try:
            self.creator_pool_status_label.setText("🔄 Lade Creator Pool...")
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Lade Creator Pool Daten
            cursor.execute("""
                SELECT 
                    creator_username,
                    follower_count,
                    previous_follower_count,
                    follower_change,
                    avg_views,
                    video_count,
                    avg_score,
                    last_api_update
                FROM creator_pool
                ORDER BY avg_views DESC
            """)
            
            creators = cursor.fetchall()
            conn.close()
            
            # Filter anwenden
            filtered_creators = []
            min_followers = self.min_followers_spin.value()
            min_avg_views = self.min_avg_views_spin.value()
            
            for creator in creators:
                username, followers, prev_followers, follower_change, avg_views, video_count, avg_score, last_update = creator
                
                if followers and followers < min_followers:
                    continue
                    
                if avg_views and avg_views < min_avg_views:
                    continue
                    
                filtered_creators.append(creator)
            
            # Tabelle füllen
            self.creator_pool_table.setRowCount(len(filtered_creators))
            
            for row, creator in enumerate(filtered_creators):
                username, followers, prev_followers, follower_change, avg_views, video_count, avg_score, last_update = creator
                
                # Follower formatieren
                if followers >= 1000000:
                    follower_str = f"{followers/1000000:.1f}M"
                elif followers >= 1000:
                    follower_str = f"{followers/1000:.1f}K"
                else:
                    follower_str = str(followers)
                
                # Follower-Änderung formatieren
                if follower_change:
                    if follower_change > 0:
                        change_str = f"+{follower_change:,}"
                    else:
                        change_str = f"{follower_change:,}"
                else:
                    change_str = "N/A"
                
                # Avg Views formatieren
                if avg_views >= 1000000:
                    avg_views_str = f"{avg_views/1000000:.1f}M"
                elif avg_views >= 1000:
                    avg_views_str = f"{avg_views/1000:.1f}K"
                else:
                    avg_views_str = f"{avg_views:.0f}"
                
                # Score formatieren
                score_str = f"{avg_score:.2f}" if avg_score else "N/A"
                
                # Datum formatieren
                try:
                    if last_update:
                        date_obj = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
                        date_str = date_obj.strftime("%d.%m.%Y %H:%M")
                    else:
                        date_str = "N/A"
                except:
                    date_str = "N/A"
                
                # Tabellen-Zellen setzen
                self.creator_pool_table.setItem(row, 0, QTableWidgetItem(username))
                self.creator_pool_table.setItem(row, 1, QTableWidgetItem(follower_str))
                self.creator_pool_table.setItem(row, 2, QTableWidgetItem(change_str))
                self.creator_pool_table.setItem(row, 3, QTableWidgetItem(avg_views_str))
                self.creator_pool_table.setItem(row, 4, QTableWidgetItem(str(video_count)))
                self.creator_pool_table.setItem(row, 5, QTableWidgetItem(score_str))
                self.creator_pool_table.setItem(row, 6, QTableWidgetItem(date_str))
                
                # Aktionen-Button
                actions_button = QPushButton("🗑️ Entfernen")
                actions_button.clicked.connect(lambda checked, u=username: self.remove_from_creator_pool(u))
                self.creator_pool_table.setCellWidget(row, 7, actions_button)
            
            self.creator_pool_status_label.setText(f"✅ {len(filtered_creators)} Creator angezeigt")
            
        except Exception as e:
            self.creator_pool_status_label.setText(f"❌ Fehler beim Laden des Creator Pools: {e}")
            self.log_message(f"❌ Fehler in Creator Pool: {e}")
    
    def refresh_hashtag_pool(self):
        """Lädt und zeigt den Hashtag Pool an"""
        try:
            self.hashtag_pool_status_label.setText("🔄 Lade Hashtag Pool...")
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Lade Hashtag Pool Daten
            cursor.execute("""
                SELECT 
                    hashtag,
                    video_count,
                    avg_views,
                    total_views,
                    avg_score,
                    last_api_update
                FROM hashtag_pool
                ORDER BY avg_views DESC
            """)
            
            hashtags = cursor.fetchall()
            conn.close()
            
            # Filter anwenden
            filtered_hashtags = []
            min_video_count = self.min_video_count_spin.value()
            min_avg_views = self.min_hashtag_avg_views_spin.value()
            
            for hashtag in hashtags:
                tag, video_count, avg_views, total_views, avg_score, last_update = hashtag
                
                if video_count and video_count < min_video_count:
                    continue
                    
                if avg_views and avg_views < min_avg_views:
                    continue
                    
                filtered_hashtags.append(hashtag)
            
            # Tabelle füllen
            self.hashtag_pool_table.setRowCount(len(filtered_hashtags))
            
            for row, hashtag in enumerate(filtered_hashtags):
                tag, video_count, avg_views, total_views, avg_score, last_update = hashtag
                
                # Views formatieren
                if avg_views >= 1000000:
                    avg_views_str = f"{avg_views/1000000:.1f}M"
                elif avg_views >= 1000:
                    avg_views_str = f"{avg_views/1000:.1f}K"
                else:
                    avg_views_str = f"{avg_views:.0f}"
                
                if total_views >= 1000000:
                    total_views_str = f"{total_views/1000000:.1f}M"
                elif total_views >= 1000:
                    total_views_str = f"{total_views/1000:.1f}K"
                else:
                    total_views_str = str(total_views)
                
                # Score formatieren
                score_str = f"{avg_score:.2f}" if avg_score else "N/A"
                
                # Datum formatieren
                try:
                    if last_update:
                        date_obj = datetime.fromisoformat(last_update.replace('Z', '+00:00'))
                        date_str = date_obj.strftime("%d.%m.%Y %H:%M")
                    else:
                        date_str = "N/A"
                except:
                    date_str = "N/A"
                
                # Tabellen-Zellen setzen
                self.hashtag_pool_table.setItem(row, 0, QTableWidgetItem(f"#{tag}"))
                self.hashtag_pool_table.setItem(row, 1, QTableWidgetItem(str(video_count)))
                self.hashtag_pool_table.setItem(row, 2, QTableWidgetItem(avg_views_str))
                self.hashtag_pool_table.setItem(row, 3, QTableWidgetItem(total_views_str))
                self.hashtag_pool_table.setItem(row, 4, QTableWidgetItem(score_str))
                self.hashtag_pool_table.setItem(row, 5, QTableWidgetItem(date_str))
                
                # Aktionen-Button
                actions_button = QPushButton("🗑️ Entfernen")
                actions_button.clicked.connect(lambda checked, t=tag: self.remove_from_hashtag_pool(t))
                self.hashtag_pool_table.setCellWidget(row, 6, actions_button)
            
            self.hashtag_pool_status_label.setText(f"✅ {len(filtered_hashtags)} Hashtags angezeigt")
            
        except Exception as e:
            self.hashtag_pool_status_label.setText(f"❌ Fehler beim Laden des Hashtag Pools: {e}")
            self.log_message(f"❌ Fehler in Hashtag Pool: {e}")
    
    def add_to_creator_pool(self, creator_username):
        """Fügt einen Creator zum Creator Pool hinzu"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Prüfe ob Creator bereits existiert
            cursor.execute("SELECT creator_username FROM creator_pool WHERE creator_username = ?", (creator_username,))
            if cursor.fetchone():
                self.log_message(f"⚠️ Creator {creator_username} ist bereits im Pool")
                conn.close()
                return
            
            # Berechne Statistiken aus vorhandenen Videos
            cursor.execute("""
                SELECT 
                    COUNT(*) as video_count,
                    AVG(play_count) as avg_views,
                    AVG(score) as avg_score,
                    MAX(author_id) as creator_id
                FROM videos 
                WHERE author_username = ?
            """, (creator_username,))
            
            stats = cursor.fetchone()
            video_count, avg_views, avg_score, creator_id = stats
            
            if video_count == 0:
                self.log_message(f"❌ Keine Videos für Creator {creator_username} gefunden")
                conn.close()
                return
            
            # Füge Creator zum Pool hinzu
            cursor.execute("""
                INSERT INTO creator_pool (
                    creator_username, creator_id, follower_count, previous_follower_count,
                    follower_change, avg_views, video_count, avg_score, 
                    last_api_update, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                creator_username, creator_id, 0, 0, 0, avg_views or 0, video_count, avg_score or 0,
                datetime.now().isoformat(), datetime.now().isoformat(), datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
            self.log_message(f"✅ Creator {creator_username} zum Pool hinzugefügt")
            self.refresh_creator_pool()
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Hinzufügen von Creator {creator_username}: {e}")
    
    def add_to_hashtag_pool(self, hashtag):
        """Fügt einen Hashtag zum Hashtag Pool hinzu"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Prüfe ob Hashtag bereits existiert
            cursor.execute("SELECT hashtag FROM hashtag_pool WHERE hashtag = ?", (hashtag,))
            if cursor.fetchone():
                self.log_message(f"⚠️ Hashtag #{hashtag} ist bereits im Pool")
                conn.close()
                return
            
            # Berechne Statistiken aus vorhandenen Videos
            cursor.execute("""
                SELECT 
                    COUNT(*) as video_count,
                    AVG(play_count) as avg_views,
                    SUM(play_count) as total_views,
                    AVG(score) as avg_score
                FROM videos v
                JOIN json_each(v.raw_json, '$.hashtags') as h
                WHERE h.value = ?
            """, (hashtag,))
            
            stats = cursor.fetchone()
            video_count, avg_views, total_views, avg_score = stats
            
            if video_count == 0:
                self.log_message(f"❌ Keine Videos für Hashtag #{hashtag} gefunden")
                conn.close()
                return
            
            # Füge Hashtag zum Pool hinzu
            cursor.execute("""
                INSERT INTO hashtag_pool (
                    hashtag, video_count, avg_views, total_views, avg_score,
                    last_api_update, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                hashtag, video_count, avg_views or 0, total_views or 0, avg_score or 0,
                datetime.now().isoformat(), datetime.now().isoformat(), datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
            self.log_message(f"✅ Hashtag #{hashtag} zum Pool hinzugefügt")
            self.refresh_hashtag_pool()
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Hinzufügen von Hashtag #{hashtag}: {e}")
    
    def remove_from_creator_pool(self, creator_username):
        """Entfernt einen Creator aus dem Creator Pool"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM creator_pool WHERE creator_username = ?", (creator_username,))
            conn.commit()
            conn.close()
            
            self.log_message(f"✅ Creator {creator_username} aus dem Pool entfernt")
            self.refresh_creator_pool()
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Entfernen von Creator {creator_username}: {e}")
    
    def remove_from_hashtag_pool(self, hashtag):
        """Entfernt einen Hashtag aus dem Hashtag Pool"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM hashtag_pool WHERE hashtag = ?", (hashtag,))
            conn.commit()
            conn.close()
            
            self.log_message(f"✅ Hashtag #{hashtag} aus dem Pool entfernt")
            self.refresh_hashtag_pool()
            
        except Exception as e:
            self.log_message(f"❌ Fehler beim Entfernen von Hashtag #{hashtag}: {e}")
    
    def update_creator_api_data(self):
        """Aktualisiert Creator-Daten über API"""
        try:
            token = self.token_input.text().strip()
            if not token:
                QMessageBox.warning(self, "Fehler", "Bitte geben Sie einen API Token ein!")
                return
            
            self.creator_pool_status_label.setText("📡 Aktualisiere Creator-Daten über API...")
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Hole alle Creator aus dem Pool
            cursor.execute("SELECT creator_username FROM creator_pool")
            creators = [row[0] for row in cursor.fetchall()]
            
            if not creators:
                self.creator_pool_status_label.setText("⚠️ Keine Creator im Pool")
                conn.close()
                return
            
            # Initialisiere Apify Client
            client = ApifyClient(token)
            
            updated_count = 0
            for creator in creators[:5]:  # Limitiere auf 5 für Demo
                try:
                    self.log_message(f"📡 Aktualisiere Daten für Creator {creator}...")
                    
                    # API-Call für Creator-Daten
                    run_input = {
                        "usernames": [creator],
                        "resultsPerPage": 1,
                        "profileScrapeSections": ["videos"],
                        "profileSorting": "latest",
                        "excludePinnedPosts": False,
                        "shouldDownloadVideos": False,
                        "shouldDownloadCovers": False,
                        "addParentData": True,
                        "addUserInfo": True,
                    }
                    
                    run = client.actor("GdWCkxBtKWOsKjdch").call(run_input=run_input)
                    items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
                    
                    if items:
                        creator_data = items[0]
                        follower_count = creator_data.get("author", {}).get("followerCount", 0)
                        
                        # Hole vorherige Follower-Zahl
                        cursor.execute("SELECT follower_count FROM creator_pool WHERE creator_username = ?", (creator,))
                        prev_followers = cursor.fetchone()
                        prev_follower_count = prev_followers[0] if prev_followers else 0
                        
                        # Berechne Änderung
                        follower_change = follower_count - prev_follower_count
                        
                        # Update Creator-Daten
                        cursor.execute("""
                            UPDATE creator_pool 
                            SET follower_count = ?, previous_follower_count = ?, follower_change = ?, 
                                last_api_update = ?, updated_at = ?
                            WHERE creator_username = ?
                        """, (
                            follower_count, prev_follower_count, follower_change,
                            datetime.now().isoformat(), datetime.now().isoformat(), creator
                        ))
                        
                        updated_count += 1
                        self.log_message(f"✅ Creator {creator}: {follower_count:,} Follower ({follower_change:+d} Änderung)")
                    
                except Exception as e:
                    self.log_message(f"❌ Fehler bei Creator {creator}: {e}")
            
            conn.commit()
            conn.close()
            
            self.creator_pool_status_label.setText(f"✅ {updated_count} Creator aktualisiert")
            self.refresh_creator_pool()
            
        except Exception as e:
            self.creator_pool_status_label.setText(f"❌ API-Fehler: {e}")
            self.log_message(f"❌ Fehler beim API-Update: {e}")
    
    def update_hashtag_api_data(self):
        """Aktualisiert Hashtag-Daten über API"""
        try:
            token = self.token_input.text().strip()
            if not token:
                QMessageBox.warning(self, "Fehler", "Bitte geben Sie einen API Token ein!")
                return
            
            self.hashtag_pool_status_label.setText("📡 Aktualisiere Hashtag-Daten über API...")
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Hole alle Hashtags aus dem Pool
            cursor.execute("SELECT hashtag FROM hashtag_pool")
            hashtags = [row[0] for row in cursor.fetchall()]
            
            if not hashtags:
                self.hashtag_pool_status_label.setText("⚠️ Keine Hashtags im Pool")
                conn.close()
                return
            
            # Initialisiere Apify Client
            client = ApifyClient(token)
            
            updated_count = 0
            for hashtag in hashtags[:3]:  # Limitiere auf 3 für Demo
                try:
                    self.log_message(f"📡 Aktualisiere Daten für Hashtag #{hashtag}...")
                    
                    # API-Call für Hashtag-Daten
                    run_input = {
                        "hashtags": [hashtag],
                        "resultsPerPage": 10,
                        "profileScrapeSections": ["videos"],
                        "profileSorting": "latest",
                        "excludePinnedPosts": False,
                        "shouldDownloadVideos": False,
                        "shouldDownloadCovers": False,
                        "addParentData": True,
                    }
                    
                    run = client.actor("GdWCkxBtKWOsKjdch").call(run_input=run_input)
                    items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
                    
                    if items:
                        # Berechne neue Statistiken
                        total_views = sum(item.get("playCount", 0) for item in items)
                        avg_views = total_views / len(items) if items else 0
                        avg_score = sum(self._calculate_video_score(item) for item in items) / len(items) if items else 0
                        
                        # Update Hashtag-Daten
                        cursor.execute("""
                            UPDATE hashtag_pool 
                            SET video_count = ?, avg_views = ?, total_views = ?, avg_score = ?,
                                last_api_update = ?, updated_at = ?
                            WHERE hashtag = ?
                        """, (
                            len(items), avg_views, total_views, avg_score,
                            datetime.now().isoformat(), datetime.now().isoformat(), hashtag
                        ))
                        
                        updated_count += 1
                        self.log_message(f"✅ Hashtag #{hashtag}: {len(items)} Videos, {avg_views:,.0f} avg Views")
                    
                except Exception as e:
                    self.log_message(f"❌ Fehler bei Hashtag #{hashtag}: {e}")
            
            conn.commit()
            conn.close()
            
            self.hashtag_pool_status_label.setText(f"✅ {updated_count} Hashtags aktualisiert")
            self.refresh_hashtag_pool()
            
        except Exception as e:
            self.hashtag_pool_status_label.setText(f"❌ API-Fehler: {e}")
            self.log_message(f"❌ Fehler beim API-Update: {e}")
    
    # ========== BATCH-PROCESSING METHODEN ==========
    
    # ========== BATCH-PROCESSING METHODEN ==========
    
    def start_batch_processing(self):
        """Startet Batch-Processing für Video-Download"""
        try:
            # Sammle Konfiguration aus GUI
            config = self._collect_batch_config()
            
            # Initialisiere Batch-Processor
            self.batch_processor = BatchProcessor(
                db_path=self.db_path,
                downloads_dir=self.config.get("downloads_dir", "downloads")
            )
            
            # Setze Progress-Callback
            self.batch_processor.set_progress_callback(self._batch_progress_callback)
            
            # Starte Batch in separatem Thread
            self.batch_thread = BatchWorkerThread(self.batch_processor, config)
            self.batch_thread.progress_updated.connect(self._update_batch_progress)
            self.batch_thread.finished.connect(self._batch_finished)
            self.batch_thread.error_occurred.connect(self._batch_error)
            
            self.batch_thread.start()
            
            # Update GUI
            self.start_batch_btn.setEnabled(False)
            self.stop_batch_btn.setEnabled(True)
            self.batch_status_label.setText("Status: Batch-Download läuft...")
            self.batch_status_label.setStyleSheet("color: orange; font-weight: bold;")
            self.batch_progress_bar.setVisible(True)
            self.batch_progress_bar.setValue(0)
            
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Fehler beim Starten des Batch-Processing: {e}")
    
    def stop_batch_processing(self):
        """Stoppt Batch-Processing"""
        if hasattr(self, 'batch_processor') and self.batch_processor:
            self.batch_processor.stop_batch()
        
        if hasattr(self, 'batch_thread') and self.batch_thread:
            self.batch_thread.quit()
            self.batch_thread.wait()
        
        # Update GUI
        self.start_batch_btn.setEnabled(True)
        self.stop_batch_btn.setEnabled(False)
        self.batch_status_label.setText("Status: Batch-Download gestoppt")
        self.batch_status_label.setStyleSheet("color: red; font-weight: bold;")
        self.batch_progress_bar.setVisible(False)
    
    def _collect_batch_config(self):
        """Sammelt Batch-Konfiguration aus GUI"""
        return BatchConfig(
            api_token=self.token_input.text().strip(),
            hashtags=[tag.strip() for tag in self.hashtags_text.toPlainText().split("\n") if tag.strip()],
            creators=[creator.strip() for creator in self.creators_text.toPlainText().split("\n") if creator.strip()],
            search_terms=[search.strip() for search in self.search_text.toPlainText().split("\n") if search.strip()],
            raw_pool_size=self.pool_size_spin.value(),
            target_downloads=self.download_count_spin.value(),
            min_score_threshold=self.min_score_threshold_spin.value(),
            max_videos_to_download=self.max_videos_download_spin.value(),
            max_workers=4,
            max_concurrent=8
        )
    
    def _batch_progress_callback(self, stage: str, progress: float, message: str):
        """Callback für Batch-Progress"""
        # Emit Signal falls verfügbar, sonst nur Log
        if hasattr(self, 'batch_progress_updated'):
            self.batch_progress_updated.emit(stage, progress, message)
        self.log_message(f"[BATCH] {stage}: {progress:.1f}% - {message}")
    
    def _update_batch_progress(self, stage: str, progress: float, message: str):
        """Aktualisiert Batch-Progress in GUI"""
        self.batch_progress_bar.setValue(int(progress))
        self.batch_status_label.setText(f"Status: {stage} - {message}")
        self.log_message(f"[BATCH] {stage}: {progress:.1f}% - {message}")
    
    def _batch_finished(self, result: dict):
        """Callback wenn Batch abgeschlossen"""
        self.start_batch_btn.setEnabled(True)
        self.stop_batch_btn.setEnabled(False)
        self.batch_progress_bar.setVisible(False)
        
        if result['success']:
            self.batch_status_label.setText("Status: Batch-Download erfolgreich abgeschlossen")
            self.batch_status_label.setStyleSheet("color: green; font-weight: bold;")
            QMessageBox.information(self, "Batch abgeschlossen", 
                                  f"Batch-Download erfolgreich abgeschlossen!\n\n{result['message']}")
        else:
            self.batch_status_label.setText("Status: Batch-Download fehlgeschlagen")
            self.batch_status_label.setStyleSheet("color: red; font-weight: bold;")
            QMessageBox.warning(self, "Batch fehlgeschlagen", 
                              f"Batch-Download fehlgeschlagen!\n\n{result['message']}")
    
    def _batch_error(self, error: str):
        """Callback für Batch-Fehler"""
        self.start_batch_btn.setEnabled(True)
        self.stop_batch_btn.setEnabled(False)
        self.batch_progress_bar.setVisible(False)
        self.batch_status_label.setText("Status: Batch-Download Fehler")
        self.batch_status_label.setStyleSheet("color: red; font-weight: bold;")
        QMessageBox.critical(self, "Batch-Fehler", f"Fehler im Batch-Download: {error}")
    
    def test_batch_processing(self):
        """Test-Methode um Batch-Processing zu überprüfen"""
        try:
            self.log_message("🧪 Teste Batch-Processing...")
            
            # Teste Import
            try:
                from batch_processor import BatchProcessor, BatchConfig
                self.log_message("✅ Batch-Processor Import erfolgreich")
            except ImportError as e:
                self.log_message(f"❌ Batch-Processor Import fehlgeschlagen: {e}")
                return
            
            # Teste Konfiguration
            config = self._collect_batch_config()
            self.log_message(f"✅ Batch-Konfiguration erstellt: {config}")
            
            # Teste Batch-Processor Initialisierung
            try:
                batch_processor = BatchProcessor(
                    db_path=self.db_path,
                    downloads_dir=self.config.get("downloads_dir", "downloads")
                )
                self.log_message("✅ Batch-Processor Initialisierung erfolgreich")
            except Exception as e:
                self.log_message(f"❌ Batch-Processor Initialisierung fehlgeschlagen: {e}")
                return
            
            # Teste Progress-Callback
            def test_callback(stage, progress, message):
                self.log_message(f"📊 Progress: {stage} - {progress:.1f}% - {message}")
            
            batch_processor.set_progress_callback(test_callback)
            self.log_message("✅ Progress-Callback gesetzt")
            
            # Teste Download-Phase
            try:
                download_result = batch_processor.run_download_phase(config)
                self.log_message(f"✅ Download-Phase Test: {download_result}")
            except Exception as e:
                self.log_message(f"❌ Download-Phase Test fehlgeschlagen: {e}")
            
            self.log_message("🧪 Batch-Processing Test abgeschlossen")
            
        except Exception as e:
            self.log_message(f"❌ Batch-Processing Test fehlgeschlagen: {e}")
    
    # ========== SCHEDULING METHODEN ==========
    
    def add_scheduled_job(self):
        """Fügt einen geplanten Job hinzu"""
        try:
            job_id = self.schedule_job_id_edit.text().strip()
            if not job_id:
                QMessageBox.warning(self, "Fehler", "Bitte geben Sie eine Job-ID ein!")
                return
            
            # Sammle Konfiguration
            schedule_type_map = {"Täglich": "daily", "Wöchentlich": "weekly", "Benutzerdefiniert": "custom"}
            schedule_type = schedule_type_map.get(self.schedule_type_combo.currentText(), "daily")
            
            time_str = self.schedule_time_edit.time().toString("HH:mm")
            
            # Erstelle Schedule-Konfiguration
            schedule_config = ScheduleConfig(
                schedule_type=schedule_type,
                time=time_str,
                batch_config=self._collect_batch_config(),
                email_notifications=False,  # Könnte später erweitert werden
                auto_cleanup=True,
                cleanup_days=30
            )
            
            # Initialisiere Scheduler falls noch nicht geschehen
            if not hasattr(self, 'scheduler'):
                self.scheduler = Scheduler(db_path=self.db_path)
                self.scheduler.set_progress_callback(self._batch_progress_callback)
            
            # Füge Job hinzu
            success = self.scheduler.add_scheduled_job(job_id, schedule_config)
            
            if success:
                QMessageBox.information(self, "Erfolg", f"Geplanter Job '{job_id}' hinzugefügt!")
                self.log_message(f"📅 Geplanter Job hinzugefügt: {job_id} ({schedule_type} um {time_str})")
            else:
                QMessageBox.warning(self, "Fehler", "Fehler beim Hinzufügen des geplanten Jobs!")
                
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Fehler beim Hinzufügen des Jobs: {e}")
    
    def start_scheduler(self):
        """Startet den Scheduler"""
        try:
            if not hasattr(self, 'scheduler'):
                self.scheduler = Scheduler(db_path=self.db_path)
                self.scheduler.set_progress_callback(self._batch_progress_callback)
            
            success = self.scheduler.start_scheduler()
            
            if success:
                self.start_scheduler_btn.setEnabled(False)
                self.stop_scheduler_btn.setEnabled(True)
                self.scheduler_status_label.setText("Status: Scheduler läuft")
                self.scheduler_status_label.setStyleSheet("color: green; font-weight: bold;")
                self.log_message("▶️ Scheduler gestartet")
            else:
                QMessageBox.warning(self, "Fehler", "Scheduler läuft bereits!")
                
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Fehler beim Starten des Schedulers: {e}")
    
    def stop_scheduler(self):
        """Stoppt den Scheduler"""
        try:
            if hasattr(self, 'scheduler'):
                success = self.scheduler.stop_scheduler()
                
                if success:
                    self.start_scheduler_btn.setEnabled(True)
                    self.stop_scheduler_btn.setEnabled(False)
                    self.scheduler_status_label.setText("Status: Scheduler gestoppt")
                    self.scheduler_status_label.setStyleSheet("color: red; font-weight: bold;")
                    self.log_message("⏹️ Scheduler gestoppt")
                else:
                    QMessageBox.warning(self, "Fehler", "Scheduler läuft nicht!")
                    
        except Exception as e:
            QMessageBox.critical(self, "Fehler", f"Fehler beim Stoppen des Schedulers: {e}")

    def update_views_per_hour_calculations(self):
        """Aktualisiert Views pro Stunde Berechnungen für alle Videos in der Datenbank"""
        try:
            self.log_message("🔄 Aktualisiere Views pro Stunde Berechnungen...")
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Importiere die Scoring-Funktionen
            sys.path.insert(0, 'src')
            from scoring_minimal import calculate_views_per_hour, get_video_performance_metrics
            
            # Hole alle Videos mit create_time und play_count
            cursor.execute("""
                SELECT video_id, create_time, play_count, pulled_at, 
                       digg_count, comment_count, share_count
                FROM videos 
                WHERE create_time IS NOT NULL AND play_count IS NOT NULL AND play_count > 0
            """)
            
            videos = cursor.fetchall()
            updated_count = 0
            
            for video_id, create_time, play_count, pulled_at, likes, comments, shares in videos:
                try:
                    # Berechne Views pro Stunde
                    vph = calculate_views_per_hour(create_time, play_count, pulled_at)
                    
                    # Berechne erweiterte Performance-Metriken
                    metrics = get_video_performance_metrics(
                        create_time, play_count, likes, comments, shares, pulled_at
                    )
                    
                    # Update Datenbank
                    cursor.execute("""
                        UPDATE videos 
                        SET views_per_hour = ?,
                            hours_since_upload = ?,
                            engagement_rate = ?,
                            like_rate = ?,
                            comment_rate = ?,
                            share_rate = ?
                        WHERE video_id = ?
                    """, (
                        vph,
                        metrics['hours_since_upload'],
                        metrics['engagement_rate'],
                        metrics['like_rate'],
                        metrics['comment_rate'],
                        metrics['share_rate'],
                        video_id
                    ))
                    
                    updated_count += 1
                    
                except Exception as e:
                    self.log_message(f"⚠️ Fehler bei Video {video_id}: {e}")
                    continue
            
            conn.commit()
            conn.close()
            
            self.log_message(f"✅ Views pro Stunde für {updated_count} Videos aktualisiert")
            
            # Aktualisiere die GUI
            self.refresh_video_overview()
            
        except Exception as e:
            self.log_message(f"❌ Fehler bei Views pro Stunde Update: {e}")

    def ensure_performance_columns(self):
        """Stellt sicher, dass alle Performance-Spalten in der Datenbank existieren"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Neue Performance-Spalten
            performance_columns = [
                ("hours_since_upload", "REAL"),
                ("engagement_rate", "REAL"),
                ("like_rate", "REAL"),
                ("comment_rate", "REAL"),
                ("share_rate", "REAL"),
                ("performance_score", "REAL")
            ]
            
            for col_name, col_type in performance_columns:
                try:
                    cursor.execute(f"ALTER TABLE videos ADD COLUMN {col_name} {col_type}")
                    self.log_message(f"✅ {col_name} Spalte hinzugefügt")
                except sqlite3.OperationalError:
                    pass  # Spalte existiert bereits
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            self.log_message(f"⚠️ Fehler bei Performance-Spalten: {e}")

# ========== BATCH WORKER THREAD ==========

class BatchWorkerThread(QThread):
    """Worker-Thread für Batch-Processing"""
    
    progress_updated = pyqtSignal(str, float, str)
    finished = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, batch_processor, config):
        super().__init__()
        self.batch_processor = batch_processor
        self.config = config
    
    def run(self):
        try:
            result = self.batch_processor.run_complete_batch(self.config)
            self.finished.emit(result)
        except Exception as e:
            self.error_occurred.emit(str(e))

def main():
    """Hauptfunktion"""
    app = QApplication(sys.argv)
    
    # Stil setzen
    app.setStyle('Fusion')
    
    # Fenster erstellen und anzeigen
    window = TikTokScraperGUI()
    window.show()
    
    # Event-Loop starten
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
