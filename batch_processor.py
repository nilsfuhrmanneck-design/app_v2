#!/usr/bin/env python3
"""
Batch Processor für TikTok Scraper
Automatische Verarbeitung: Scraping → Scoring → Download
"""

import sqlite3
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from pathlib import Path
import threading
from concurrent.futures import ThreadPoolExecutor

# Import der bestehenden Module
from scoring_minimal import ensure_db, score_item
from parallel_downloader import ParallelDownloader

# Logging konfigurieren
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class BatchConfig:
    """Konfiguration für Batch-Processing"""
    # Scraping-Konfiguration
    api_token: str
    hashtags: List[str] = None
    creators: List[str] = None
    search_terms: List[str] = None
    raw_pool_size: int = 100
    target_downloads: int = 20
    
    # Scoring-Schwellen
    min_score_threshold: float = 2.0
    max_videos_to_download: int = 50
    
    # Download-Konfiguration
    max_workers: int = 4
    max_concurrent: int = 8
    
    # Batch-Konfiguration
    auto_retry_failed: bool = True
    max_retries: int = 3
    save_metadata: bool = True
    
    def to_dict(self) -> Dict:
        return {
            'api_token': self.api_token,
            'hashtags': self.hashtags or [],
            'creators': self.creators or [],
            'search_terms': self.search_terms or [],
            'raw_pool_size': self.raw_pool_size,
            'target_downloads': self.target_downloads,
            'min_score_threshold': self.min_score_threshold,
            'max_videos_to_download': self.max_videos_to_download,
            'max_workers': self.max_workers,
            'max_concurrent': self.max_concurrent,
            'auto_retry_failed': self.auto_retry_failed,
            'max_retries': self.max_retries,
            'save_metadata': self.save_metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'BatchConfig':
        return cls(**data)

class BatchProcessor:
    """Batch-Processor für Download bereits gescrapter und gescorter Videos
    
    Workflow:
    1. Scoring überprüfen (falls noch nicht erfolgt)
    2. Download der besten Videos basierend auf Score-Schwelle
    
    Das Scraping erfolgt bereits in der Hauptanwendung (tiktok_scraper_complete.py)
    """
    
    def __init__(self, db_path: str = "tiktok_scraper.db", 
                 downloads_dir: str = "downloads"):
        self.db_path = db_path
        self.downloads_dir = downloads_dir
        self.is_running = False
        self.current_batch = None
        self.progress_callback = None
        
        # Initialisiere Komponenten
        self.scraper = None  # Wird bei Bedarf initialisiert
        self.downloader = ParallelDownloader(
            db_path=db_path,
            downloads_dir=downloads_dir
        )
        
        # Stelle sicher, dass der Download-Ordner existiert
        import os
        os.makedirs(downloads_dir, exist_ok=True)
    
    def set_download_directory(self, downloads_dir: str):
        """Setzt den Download-Ordner für den Batch-Processor"""
        import os
        self.downloads_dir = downloads_dir
        os.makedirs(downloads_dir, exist_ok=True)
        
        # Aktualisiere Downloader mit neuem Ordner
        self.downloader.set_download_directory(downloads_dir)
        
        logger.info(f"Batch-Processor Download-Ordner geändert zu: {downloads_dir}")
        
        # Batch-Statistiken
        self.batch_stats = {
            'total_batches': 0,
            'successful_batches': 0,
            'failed_batches': 0,
            'total_videos_scraped': 0,
            'total_videos_downloaded': 0,
            'total_errors': 0
        }
    
    def set_progress_callback(self, callback: Callable):
        """Setzt Callback für Fortschritts-Updates"""
        self.progress_callback = callback
    
    def _update_progress(self, stage: str, progress: float, message: str):
        """Sendet Fortschritts-Update"""
        if self.progress_callback:
            self.progress_callback(stage, progress, message)
    
    def initialize_scraper(self, config: BatchConfig):
        """Initialisiert den Scraper mit der Konfiguration"""
        try:
            # Erstelle Scraper-Instanz (vereinfacht für Batch-Processing)
            self.scraper = {
                'api_token': config.api_token,
                'hashtags': config.hashtags or [],
                'creators': config.creators or [],
                'search_terms': config.search_terms or [],
                'raw_pool_size': config.raw_pool_size,
                'target_downloads': config.target_downloads
            }
            logger.info("Scraper initialisiert")
            return True
        except Exception as e:
            logger.error(f"Fehler beim Initialisieren des Scrapers: {e}")
            return False
    
    # Scraping-Phase wird NICHT benötigt - Videos sind bereits in der Datenbank
    # Das Scraping erfolgt in der Hauptanwendung (tiktok_scraper_complete.py)
    
    def run_scoring_phase(self, config: BatchConfig) -> Dict[str, any]:
        """Führt die Scoring-Phase durch"""
        try:
            self._update_progress("scoring", 0.0, "Starte Scoring-Phase...")
            
            # Lade ungescorpte Videos
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT video_id, url, create_time, views, followers, 
                       author_username, likes, comments, shares
                FROM videos 
                WHERE score_z_star IS NULL
                ORDER BY create_time DESC
            """)
            
            unscored_videos = cursor.fetchall()
            conn.close()
            
            if not unscored_videos:
                return {
                    "success": True,
                    "scored_videos": 0,
                    "message": "Keine Videos zum Scoren gefunden"
                }
            
            # Score Videos
            scored_count = 0
            for i, video_data in enumerate(unscored_videos):
                try:
                    video_id, url, create_time, views, followers, author, likes, comments, shares = video_data
                    
                    # Führe Scoring durch
                    score_result = score_item(
                        conn=sqlite3.connect(self.db_path),
                        create_time=create_time,
                        views=views,
                        followers=followers,
                        account_handle=author,
                        likes=likes,
                        comments=comments,
                        shares=shares
                    )
                    
                    # Speichere Score in Datenbank
                    conn = sqlite3.connect(self.db_path)
                    cursor = conn.cursor()
                    cursor.execute("""
                        UPDATE videos 
                        SET score_z_anr = ?, score_z_cbr = ?, score_z_star = ?,
                            score_s_raw = ?, age_bucket = ?, follower_decile = ?,
                            views_per_hour = ?
                        WHERE video_id = ?
                    """, (
                        score_result.get('z_anr', 0),
                        score_result.get('z_cbr', 0),
                        score_result.get('z_star', 0),
                        score_result.get('s_raw', 0),
                        score_result.get('age_bucket', ''),
                        score_result.get('follower_decile', 5),
                        score_result.get('views_per_hour', 0),
                        video_id
                    ))
                    conn.commit()
                    conn.close()
                    
                    scored_count += 1
                    
                    # Progress Update
                    progress = (i + 1) / len(unscored_videos) * 100
                    self._update_progress("scoring", progress, f"Scored {scored_count}/{len(unscored_videos)} Videos")
                    
                except Exception as e:
                    logger.error(f"Fehler beim Scoren von Video {video_id}: {e}")
                    continue
            
            self._update_progress("scoring", 100.0, f"Scoring abgeschlossen: {scored_count} Videos")
            
            return {
                "success": True,
                "scored_videos": scored_count,
                "message": f"Scoring erfolgreich: {scored_count} Videos gescort"
            }
            
        except Exception as e:
            logger.error(f"Fehler in Scoring-Phase: {e}")
            return {
                "success": False,
                "message": f"Scoring fehlgeschlagen: {str(e)}"
            }
    
    def run_download_phase(self, config: BatchConfig) -> Dict[str, any]:
        """Führt die Download-Phase durch"""
        try:
            self._update_progress("download", 0.0, "Starte Download-Phase...")
            
            def download_progress_callback(progress, downloaded, failed):
                self._update_progress("download", progress, 
                                    f"Downloads: {downloaded} erfolgreich, {failed} fehlgeschlagen")
            
            # Lade Videos basierend auf Score-Schwelle
            result = self.downloader.download_by_score_threshold(
                min_score=config.min_score_threshold,
                max_videos=config.max_videos_to_download,
                progress_callback=download_progress_callback
            )
            
            self._update_progress("download", 100.0, 
                                f"Download abgeschlossen: {result['downloaded_count']} Videos")
            
            return result
            
        except Exception as e:
            logger.error(f"Fehler in Download-Phase: {e}")
            return {
                "success": False,
                "message": f"Download fehlgeschlagen: {str(e)}"
            }
    
    def run_complete_batch(self, config: BatchConfig) -> Dict[str, any]:
        """Führt NUR Batch-Download durch (Scraping und Scoring bereits erfolgt)"""
        if self.is_running:
            return {
                "success": False,
                "message": "Batch bereits in Ausführung"
            }
        
        self.is_running = True
        self.current_batch = {
            'start_time': datetime.now(),
            'config': config,
            'results': {}
        }
        
        try:
            logger.info("Starte Batch-Download...")
            self._update_progress("batch", 0.0, "Initialisiere Batch-Download...")
            
            # Phase 1: Scoring überprüfen (falls noch nicht erfolgt)
            self._update_progress("batch", 10.0, "Phase 1/2: Scoring überprüfen...")
            scoring_result = self.run_scoring_phase(config)
            self.current_batch['results']['scoring'] = scoring_result
            
            if not scoring_result['success']:
                return self._finalize_batch(False, "Scoring fehlgeschlagen")
            
            # Phase 2: Download (HAUPTZIEL)
            self._update_progress("batch", 30.0, "Phase 2/2: Download echte Videos...")
            download_result = self.run_download_phase(config)
            self.current_batch['results']['download'] = download_result
            
            # Finalisierung
            success = scoring_result['success'] and download_result['success']
            
            return self._finalize_batch(success, "Batch-Download abgeschlossen")
            
        except Exception as e:
            logger.error(f"Unerwarteter Fehler im Batch-Download: {e}")
            return self._finalize_batch(False, f"Unerwarteter Fehler: {str(e)}")
        
        finally:
            self.is_running = False
    
    def _finalize_batch(self, success: bool, message: str) -> Dict[str, any]:
        """Finalisiert den Batch und aktualisiert Statistiken"""
        self.current_batch['end_time'] = datetime.now()
        self.current_batch['success'] = success
        self.current_batch['message'] = message
        
        # Aktualisiere Statistiken
        self.batch_stats['total_batches'] += 1
        if success:
            self.batch_stats['successful_batches'] += 1
        else:
            self.batch_stats['failed_batches'] += 1
        
        # Zähle Videos (Scraping bereits erfolgt, nur Download zählen)
        if 'download' in self.current_batch['results']:
            self.batch_stats['total_videos_downloaded'] += self.current_batch['results']['download'].get('downloaded_count', 0)
        
        self._update_progress("batch", 100.0, message)
        
        # Speichere Batch-Report
        self._save_batch_report()
        
        return {
            "success": success,
            "message": message,
            "batch_stats": self.batch_stats,
            "batch_details": self.current_batch
        }
    
    def _save_batch_report(self):
        """Speichert Batch-Report"""
        if not self.current_batch:
            return
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'batch': self.current_batch,
            'stats': self.batch_stats
        }
        
        # Speichere in Datenbank
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Erstelle Tabelle falls nicht vorhanden
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS batch_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                report_data TEXT,
                success BOOLEAN
            )
        """)
        
        # Konvertiere datetime Objekte zu Strings für JSON Serialization
        def datetime_converter(obj):
            if isinstance(obj, datetime):
                return obj.isoformat()
            raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
        
        cursor.execute("""
            INSERT INTO batch_reports (timestamp, report_data, success)
            VALUES (?, ?, ?)
        """, (
            report['timestamp'],
            json.dumps(report, default=datetime_converter),
            self.current_batch['success']
        ))
        
        conn.commit()
        conn.close()
        
        logger.info("Batch-Report gespeichert")
    
    def get_batch_history(self, limit: int = 10) -> List[Dict]:
        """Gibt Batch-Historie zurück"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT timestamp, report_data, success
            FROM batch_reports
            ORDER BY timestamp DESC
            LIMIT ?
        """, (limit,))
        
        history = []
        for row in cursor.fetchall():
            timestamp, report_data, success = row
            try:
                report = json.loads(report_data)
                history.append({
                    'timestamp': timestamp,
                    'success': success,
                    'batch': report.get('batch', {}),
                    'stats': report.get('stats', {})
                })
            except:
                continue
        
        conn.close()
        return history
    
    def stop_batch(self):
        """Stoppt laufenden Batch"""
        if self.is_running:
            self.is_running = False
            logger.info("Batch-Processing gestoppt")
            return True
        return False

# Beispiel-Nutzung
if __name__ == "__main__":
    # Beispiel-Konfiguration
    config = BatchConfig(
        api_token="your_api_token_here",
        hashtags=["viral", "funny"],
        creators=["nba", "natgeo"],
        search_terms=["street workout"],
        raw_pool_size=50,
        target_downloads=10,
        min_score_threshold=2.5,
        max_videos_to_download=20,
        max_workers=4,
        max_concurrent=8
    )
    
    # Initialisiere Processor
    processor = BatchProcessor()
    
    def progress_callback(stage, progress, message):
        print(f"[{stage.upper()}] {progress:.1f}% - {message}")
    
    processor.set_progress_callback(progress_callback)
    
    # Führe Batch aus
    print("🚀 Starte Batch-Processing...")
    result = processor.run_complete_batch(config)
    
    print(f"\n📊 Batch-Ergebnis:")
    print(f"✅ Erfolgreich: {result['success']}")
    print(f"📝 Nachricht: {result['message']}")
    print(f"📈 Statistiken: {result['batch_stats']}")
