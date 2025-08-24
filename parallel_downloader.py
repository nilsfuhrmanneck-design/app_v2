#!/usr/bin/env python3
"""
Parallel Downloader für TikTok Videos
Führt parallele Downloads in höchster Qualität nach dem Scraping-Prozess durch
"""

import os
import sqlite3
import asyncio
import yt_dlp
import threading
import queue
import time
import requests
import re
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import logging
from datetime import datetime

# Logging konfigurieren
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    logger.warning("⚠️ aiohttp nicht verfügbar - parallele Downloads werden deaktiviert")

@dataclass
class DownloadTask:
    """Repräsentiert eine Download-Aufgabe"""
    video_id: str
    url: str
    author_username: str
    score: float
    priority: int = 0  # Höhere Scores = höhere Priorität
    
    def __lt__(self, other):
        return self.priority > other.priority  # Für Priority Queue (höchste zuerst)

class ParallelDownloader:
    """Paralleler Downloader für TikTok Videos in höchster Qualität"""
    
    def __init__(self, db_path: str = "tiktok_scraper.db", 
                 downloads_dir: str = "downloads",
                 max_workers: int = 4,
                 max_concurrent: int = 8):
        self.db_path = db_path
        self.downloads_dir = Path(downloads_dir)
        self.downloads_dir.mkdir(exist_ok=True)
        self.max_workers = max_workers
        self.max_concurrent = max_concurrent
        
        # Download-Queue für Priorisierung
        self.download_queue = queue.PriorityQueue()
        self.downloaded_videos = set()
        self.failed_downloads = []
        
        # Progress Tracking
        self.total_videos = 0
        self.downloaded_count = 0
        self.failed_count = 0
        
        # YT-DLP Konfiguration für höchste Qualität
        self.ydl_opts = {
            'format': 'best[height<=1080]/best',  # Höchste Qualität bis 1080p
            'outtmpl': str(self.downloads_dir / '%(id)s.%(ext)s'),  # Nur Video-ID als Dateiname
            'writesubtitles': False,
            'writeautomaticsub': False,
            'ignoreerrors': True,
            'no_warnings': True,
            'quiet': True,
            'extractaudio': False,
            'audioformat': 'mp3',
            'audioquality': '0',
            'prefer_ffmpeg': True,
            'keepvideo': True,
            'writethumbnail': True,
            'writedescription': True,
            'writeinfojson': True,
            'writemetadata': True,
            'embedmetadata': True,
            'addmetadata': True,
            'geo_bypass': True,
            'geo_bypass_country': 'US',
            'geo_bypass_ip_block': '1.1.1.1',
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }
        }
        
        # Alternative Download-Methoden
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
    
    def set_download_directory(self, downloads_dir: str):
        """Setzt den Download-Ordner und aktualisiert alle Pfade"""
        self.downloads_dir = Path(downloads_dir)
        self.downloads_dir.mkdir(exist_ok=True)
        
        # Aktualisiere YT-DLP Optionen mit neuem Pfad
        self.ydl_opts['outtmpl'] = str(self.downloads_dir / '%(id)s.%(ext)s')
        
        logger.info(f"Download-Ordner geändert zu: {self.downloads_dir}")
    
    def load_videos_for_download(self, min_score: float = 0.0, limit: Optional[int] = None) -> List[DownloadTask]:
        """Lädt Videos aus der Datenbank für Download"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Hole Videos mit hohen Scores, die noch nicht heruntergeladen wurden
        query = """
        SELECT v.video_id, v.url, v.author_username, COALESCE(v.score_z_star, v.score, 0.0) as score,
               CASE WHEN v.local_path IS NOT NULL AND v.local_path != '' THEN 1 ELSE 0 END as already_downloaded
        FROM videos v
        WHERE COALESCE(v.score_z_star, v.score, 0.0) >= ?
          AND v.url IS NOT NULL
          AND v.url != ''
        ORDER BY COALESCE(v.score_z_star, v.score, 0.0) DESC
        """
        
        if limit:
            query += f" LIMIT {limit}"
        
        cursor.execute(query, (min_score,))
        rows = cursor.fetchall()
        conn.close()
        
        download_tasks = []
        for row in rows:
            try:
                video_id, url, author, score, already_downloaded = row
            except ValueError as e:
                logger.error(f"❌ Unpacking error for row {row}: {e}")
                continue
            
            # Überspringe bereits heruntergeladene Videos
            if already_downloaded:
                continue
            
            # Prüfe ob Video bereits im downloads Ordner existiert (nach Video-ID)
            video_files = list(self.downloads_dir.glob(f"{video_id}.*"))
            if video_files:
                logger.info(f"Video {video_id} bereits vorhanden, überspringe")
                continue
            
            task = DownloadTask(
                video_id=video_id,
                url=url,
                author_username=author or "unknown",
                score=score or 0.0,
                priority=int((score or 0.0) * 1000)  # Score als Priorität
            )
            download_tasks.append(task)
        
        logger.info(f"Geladen: {len(download_tasks)} Videos für Download (Score >= {min_score})")
        return download_tasks
    
    def extract_video_url_from_tiktok(self, url: str) -> Optional[str]:
        """Extrahiert die direkte Video-URL aus TikTok-Links"""
        try:
            # Methode 1: Direkte URL-Extraktion
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            # Suche nach Video-URLs in der HTML-Antwort
            video_patterns = [
                r'"downloadAddr":"([^"]+)"',
                r'"playAddr":"([^"]+)"',
                r'"video":{"url":"([^"]+)"',
                r'https://[^"]*\.mp4[^"]*',
                r'https://[^"]*\.mov[^"]*'
            ]
            
            for pattern in video_patterns:
                matches = re.findall(pattern, response.text)
                if matches:
                    video_url = matches[0].replace('\\u002F', '/').replace('\\/', '/')
                    if video_url.startswith('http'):
                        logger.info(f"Video-URL gefunden: {video_url[:50]}...")
                        return video_url
            
            # Methode 2: JSON-Extraktion
            json_patterns = [
                r'<script id="SIGI_STATE" type="application/json">(.*?)</script>',
                r'window\._SSR_HYDRATED_DATA\s*=\s*({.*?});',
                r'window\.__INITIAL_STATE__\s*=\s*({.*?});'
            ]
            
            for pattern in json_patterns:
                matches = re.findall(pattern, response.text, re.DOTALL)
                if matches:
                    try:
                        data = json.loads(matches[0])
                        # Rekursiv nach Video-URLs suchen
                        video_url = self._find_video_url_in_json(data)
                        if video_url:
                            return video_url
                    except json.JSONDecodeError:
                        continue
            
            return None
            
        except Exception as e:
            logger.error(f"Fehler beim Extrahieren der Video-URL: {e}")
            return None
    
    def _find_video_url_in_json(self, data: any) -> Optional[str]:
        """Rekursiv nach Video-URLs in JSON-Daten suchen"""
        if isinstance(data, dict):
            for key, value in data.items():
                if key in ['downloadAddr', 'playAddr', 'url', 'videoUrl'] and isinstance(value, str):
                    if value.startswith('http') and any(ext in value.lower() for ext in ['.mp4', '.mov', '.webm']):
                        return value
                elif isinstance(value, (dict, list)):
                    result = self._find_video_url_in_json(value)
                    if result:
                        return result
        elif isinstance(data, list):
            for item in data:
                result = self._find_video_url_in_json(item)
                if result:
                    return result
        return None
    
    def download_video_direct(self, task: DownloadTask) -> Tuple[bool, str, Optional[str]]:
        """Direkter Download mit requests (Fallback-Methode)"""
        try:
            logger.info(f"Versuche direkten Download: {task.video_id}")
            
            # Extrahiere Video-URL
            video_url = self.extract_video_url_from_tiktok(task.url)
            if not video_url:
                return False, f"Keine Video-URL gefunden für {task.video_id}", None
            
            # Lokaler Dateipfad (nur Video-ID)
            local_filename = f"{task.video_id}.mp4"
            local_path = self.downloads_dir / local_filename
            
            # Prüfe ob bereits vorhanden
            if local_path.exists():
                logger.info(f"Video bereits vorhanden: {local_filename}")
                return True, str(local_path), f"Video von {task.author_username}"
            
            # Download mit Stream
            response = self.session.get(video_url, stream=True, timeout=30)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            downloaded_size = 0
            
            with open(local_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded_size += len(chunk)
                        
                        # Progress-Logging
                        if total_size > 0:
                            progress = (downloaded_size / total_size) * 100
                            if downloaded_size % (1024 * 1024) == 0:  # Jeden MB
                                logger.info(f"Download Progress {task.video_id}: {progress:.1f}%")
            
            # Prüfe Dateigröße
            if local_path.stat().st_size < 1024:  # Weniger als 1KB
                local_path.unlink()  # Lösche leere Datei
                return False, f"Download zu klein für {task.video_id}", None
            
            logger.info(f"✅ Direkter Download erfolgreich: {task.video_id} -> {local_filename}")
            return True, str(local_path), f"Video von {task.author_username}"
            
        except Exception as e:
            error_msg = f"Direkter Download fehlgeschlagen für {task.video_id}: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None
    
    def download_video_with_alternative_ydl(self, task: DownloadTask) -> Tuple[bool, str, Optional[str]]:
        """Alternative YT-DLP Konfiguration für problematische Videos"""
        try:
            logger.info(f"Versuche alternative YT-DLP Konfiguration: {task.video_id}")
            
            # Alternative YT-DLP Optionen
            alt_ydl_opts = {
                'format': 'best',  # Einfachste Qualität
                'outtmpl': str(self.downloads_dir / f'{task.video_id}.%(ext)s'),  # Nur Video-ID
                'ignoreerrors': True,
                'no_warnings': True,
                'quiet': True,
                'extractaudio': False,
                'prefer_ffmpeg': False,  # Kein FFmpeg
                'geo_bypass': True,
                'geo_bypass_country': 'US',
                'http_headers': {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.5',
                    'Accept-Encoding': 'gzip, deflate',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                }
            }
            
            with yt_dlp.YoutubeDL(alt_ydl_opts) as ydl:
                # Versuche Download ohne Info-Extraktion
                ydl.download([task.url])
                
                # Finde heruntergeladene Datei
                video_files = list(self.downloads_dir.glob(f"{task.video_id}.*"))
                if not video_files:
                    return False, f"Keine Datei gefunden nach alternativem Download für {task.video_id}", None
                
                # Nehme die größte Datei
                video_file = max(video_files, key=lambda f: f.stat().st_size)
                
                # Minimal Info für Datenbank
                minimal_info = {
                    'title': f"Video von {task.author_username}",
                    'duration': 0,
                    'view_count': 0,
                    'like_count': 0,
                    'comment_count': 0,
                    'upload_date': datetime.now().strftime('%Y%m%d'),
                    'thumbnail': '',
                    'description': '',
                    'tags': [],
                    'categories': [],
                    'format': video_file.suffix[1:] if video_file.suffix else 'mp4',
                    'filesize': video_file.stat().st_size,
                    'resolution': 'unknown',
                    'fps': 0,
                    'vcodec': 'unknown',
                    'acodec': 'unknown',
                    'download_time': datetime.now().isoformat()
                }
                
                self._update_database(task.video_id, str(video_file), minimal_info)
                
                logger.info(f"✅ Alternative YT-DLP erfolgreich: {task.video_id} -> {video_file.name}")
                return True, str(video_file), minimal_info['title']
                
        except Exception as e:
            error_msg = f"Alternative YT-DLP fehlgeschlagen für {task.video_id}: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None
    
    def download_video(self, task: DownloadTask) -> Tuple[bool, str, Optional[str]]:
        """Lädt ein einzelnes Video herunter mit mehreren Fallback-Methoden"""
        try:
            logger.info(f"Starte Download: {task.video_id} (Score: {task.score:.2f})")
            
            # Methode 1: YT-DLP (Standard)
            try:
                logger.info(f"Versuche YT-DLP Download: {task.video_id}")
                
                # Erstelle spezifische YT-DLP Optionen für dieses Video
                video_ydl_opts = self.ydl_opts.copy()
                video_ydl_opts['outtmpl'] = str(self.downloads_dir / f'{task.video_id}.%(ext)s')
                
                # YT-DLP Download
                with yt_dlp.YoutubeDL(video_ydl_opts) as ydl:
                    try:
                        # Extrahiere Video-Info
                        info = ydl.extract_info(task.url, download=False)
                        
                        if not info:
                            raise Exception("Keine Video-Info verfügbar")
                        
                        # Starte Download
                        ydl.download([task.url])
                        
                        # Finde heruntergeladene Datei
                        video_files = list(self.downloads_dir.glob(f"{task.video_id}.*"))
                        if not video_files:
                            raise Exception("Keine Datei gefunden nach Download")
                        
                        # Nehme die größte Datei (höchste Qualität)
                        video_file = max(video_files, key=lambda f: f.stat().st_size)
                        
                        # Aktualisiere Datenbank
                        self._update_database(task.video_id, str(video_file), info)
                        
                        logger.info(f"✅ YT-DLP Download erfolgreich: {task.video_id} -> {video_file.name}")
                        return True, str(video_file), info.get('title', 'Unknown')
                        
                    except Exception as ydl_error:
                        logger.warning(f"YT-DLP fehlgeschlagen für {task.video_id}: {ydl_error}")
                        raise ydl_error
                
            except Exception as ydl_error:
                # Spezifische Behandlung für TikTok API-Änderungen
                if "not enough values to unpack" in str(ydl_error) or "Video unavailable" in str(ydl_error):
                    logger.info(f"YT-DLP nicht verfügbar für {task.video_id}, versuche direkten Download...")
                else:
                    logger.warning(f"YT-DLP Fehler für {task.video_id}: {ydl_error}")
                
                # Methode 2: Direkter Download (Fallback)
                logger.info(f"Versuche direkten Download für {task.video_id}...")
                success, message, title = self.download_video_direct(task)
                
                if success:
                    # Aktualisiere Datenbank mit minimalen Metadaten
                    minimal_info = {
                        'title': title or f"Video von {task.author_username}",
                        'duration': 0,
                        'view_count': 0,
                        'like_count': 0,
                        'comment_count': 0,
                        'upload_date': datetime.now().strftime('%Y%m%d'),
                        'thumbnail': '',
                        'description': '',
                        'tags': [],
                        'categories': [],
                        'format': 'mp4',
                        'filesize': Path(message).stat().st_size if Path(message).exists() else 0,
                        'resolution': 'unknown',
                        'fps': 0,
                        'vcodec': 'unknown',
                        'acodec': 'unknown',
                        'download_time': datetime.now().isoformat()
                    }
                    self._update_database(task.video_id, message, minimal_info)
                    return True, message, title
                
                # Methode 3: Alternative YT-DLP Konfiguration (zweiter Fallback)
                logger.info(f"Versuche alternative YT-DLP für {task.video_id}...")
                success, message, title = self.download_video_with_alternative_ydl(task)
                
                if success:
                    return True, message, title
                else:
                    return False, f"Alle Download-Methoden fehlgeschlagen für {task.video_id}: {message}", None
                
        except Exception as e:
            error_msg = f"Download fehlgeschlagen für {task.video_id}: {str(e)}"
            logger.error(error_msg)
            return False, error_msg, None
    
    def _update_database(self, video_id: str, local_path: str, info: Dict):
        """Aktualisiert die Datenbank mit Download-Informationen"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Aktualisiere local_path und Download-Zeit
            cursor.execute("""
                UPDATE videos 
                SET local_path = ?, downloaded_at = ?
                WHERE video_id = ?
            """, (local_path, datetime.now().isoformat(), video_id))
            
            # Speichere zusätzliche Metadaten
            metadata = {
                'title': info.get('title', ''),
                'duration': info.get('duration', 0),
                'view_count': info.get('view_count', 0),
                'like_count': info.get('like_count', 0),
                'comment_count': info.get('comment_count', 0),
                'upload_date': info.get('upload_date', ''),
                'thumbnail': info.get('thumbnail', ''),
                'description': info.get('description', ''),
                'tags': info.get('tags', []),
                'categories': info.get('categories', []),
                'format': info.get('format', ''),
                'filesize': info.get('filesize', 0),
                'resolution': info.get('resolution', ''),
                'fps': info.get('fps', 0),
                'vcodec': info.get('vcodec', ''),
                'acodec': info.get('acodec', ''),
                'download_time': datetime.now().isoformat()
            }
            
            # Speichere Metadaten als JSON
            cursor.execute("""
                UPDATE videos 
                SET download_metadata = ?
                WHERE video_id = ?
            """, (json.dumps(metadata), video_id))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Fehler beim Aktualisieren der Datenbank für {video_id}: {e}")
    
    def download_parallel(self, tasks: List[DownloadTask], 
                         progress_callback=None) -> Dict[str, any]:
        """Führt sequentielle Downloads durch (nicht mehr parallel)"""
        if not tasks:
            return {"success": True, "message": "Keine Videos zum Download"}
        
        self.total_videos = len(tasks)
        self.downloaded_count = 0
        self.failed_count = 0
        self.failed_downloads = []
        
        logger.info(f"Starte sequentielle Downloads: {self.total_videos} Videos")
        
        # Sequentielle Downloads statt parallele
        for i, task in enumerate(tasks):
            try:
                logger.info(f"Download {i+1}/{self.total_videos}: {task.video_id}")
                success, message, title = self.download_video(task)
                
                if success:
                    self.downloaded_count += 1
                    self.downloaded_videos.add(task.video_id)
                    logger.info(f"✅ {task.video_id}: {title}")
                else:
                    self.failed_count += 1
                    self.failed_downloads.append({
                        'video_id': task.video_id,
                        'url': task.url,
                        'error': message
                    })
                    logger.error(f"❌ {task.video_id}: {message}")
                
                # Progress Callback
                if progress_callback:
                    progress = (self.downloaded_count + self.failed_count) / self.total_videos * 100
                    progress_callback(progress, self.downloaded_count, self.failed_count)
                
                # Kurze Pause zwischen Downloads um Rate-Limiting zu vermeiden
                time.sleep(1)
                
            except Exception as e:
                self.failed_count += 1
                error_msg = f"Unerwarteter Fehler bei {task.video_id}: {str(e)}"
                self.failed_downloads.append({
                    'video_id': task.video_id,
                    'url': task.url,
                    'error': error_msg
                })
                logger.error(error_msg)
        
        # Zusammenfassung
        result = {
            "success": True,
            "total_videos": self.total_videos,
            "downloaded_count": self.downloaded_count,
            "failed_count": self.failed_count,
            "success_rate": self.downloaded_count / self.total_videos if self.total_videos > 0 else 0,
            "failed_downloads": self.failed_downloads,
            "message": f"Downloads abgeschlossen: {self.downloaded_count}/{self.total_videos} erfolgreich"
        }
        
        logger.info(f"Download-Session abgeschlossen: {result['message']}")
        return result
    
    def download_by_score_threshold(self, min_score: float = 2.0, 
                                   max_videos: Optional[int] = None,
                                   progress_callback=None) -> Dict[str, any]:
        """Lädt Videos basierend auf Score-Schwelle herunter"""
        # Lade Videos für Download
        tasks = self.load_videos_for_download(min_score, max_videos)
        
        if not tasks:
            return {
                "success": False, 
                "message": f"Keine Videos mit Score >= {min_score} gefunden"
            }
        
        # Sortiere nach Priorität (Score)
        tasks.sort(key=lambda t: t.priority, reverse=True)
        
        # Führe parallele Downloads durch
        return self.download_parallel(tasks, progress_callback)
    
    def download_top_videos(self, top_n: int = 10, 
                           progress_callback=None) -> Dict[str, any]:
        """Lädt die Top-N Videos herunter"""
        # Lade alle verfügbaren Videos
        tasks = self.load_videos_for_download(min_score=0.0)
        
        if not tasks:
            return {
                "success": False, 
                "message": "Keine Videos zum Download gefunden"
            }
        
        # Sortiere nach Score und nehme Top-N
        tasks.sort(key=lambda t: t.priority, reverse=True)
        top_tasks = tasks[:top_n]
        
        logger.info(f"Lade Top-{len(top_tasks)} Videos herunter (Scores: {[t.score for t in top_tasks]})")
        
        # Führe parallele Downloads durch
        return self.download_parallel(top_tasks, progress_callback)
    
    def retry_failed_downloads(self, progress_callback=None) -> Dict[str, any]:
        """Wiederholt fehlgeschlagene Downloads"""
        if not self.failed_downloads:
            return {
                "success": True,
                "message": "Keine fehlgeschlagenen Downloads zum Wiederholen"
            }
        
        logger.info(f"Wiederhole {len(self.failed_downloads)} fehlgeschlagene Downloads")
        
        # Erstelle Tasks aus fehlgeschlagenen Downloads
        retry_tasks = []
        for failed in self.failed_downloads:
            task = DownloadTask(
                video_id=failed['video_id'],
                url=failed['url'],
                author_username="unknown",
                score=0.0,
                priority=0
            )
            retry_tasks.append(task)
        
        # Führe parallele Downloads durch
        return self.download_parallel(retry_tasks, progress_callback)
    
    def get_download_stats(self) -> Dict[str, any]:
        """Gibt Download-Statistiken zurück"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Gesamtanzahl Videos
        cursor.execute("SELECT COUNT(*) FROM videos")
        total_videos = cursor.fetchone()[0]
        
        # Heruntergeladene Videos
        cursor.execute("SELECT COUNT(*) FROM videos WHERE local_path IS NOT NULL AND local_path != ''")
        downloaded_videos = cursor.fetchone()[0]
        
        # Videos nach Score-Kategorien
        cursor.execute("""
            SELECT 
                CASE 
                    WHEN score_z_star >= 5 THEN 'Sehr hoch (5+)'
                    WHEN score_z_star >= 3 THEN 'Hoch (3-5)'
                    WHEN score_z_star >= 1 THEN 'Mittel (1-3)'
                    ELSE 'Niedrig (<1)'
                END as score_category,
                COUNT(*) as count
            FROM videos 
            WHERE score_z_star IS NOT NULL
            GROUP BY score_category
            ORDER BY score_z_star DESC
        """)
        score_distribution = dict(cursor.fetchall())
        
        # Neueste Downloads
        cursor.execute("""
            SELECT video_id, author_username, score_z_star, downloaded_at
            FROM videos 
            WHERE downloaded_at IS NOT NULL
            ORDER BY downloaded_at DESC
            LIMIT 10
        """)
        recent_downloads = cursor.fetchall()
        
        conn.close()
        
        return {
            "total_videos": total_videos,
            "downloaded_videos": downloaded_videos,
            "download_rate": downloaded_videos / total_videos if total_videos > 0 else 0,
            "score_distribution": score_distribution,
            "recent_downloads": recent_downloads,
            "downloads_dir_size": self._get_directory_size(self.downloads_dir)
        }
    
    def _get_directory_size(self, directory: Path) -> int:
        """Berechnet die Größe eines Verzeichnisses in Bytes"""
        total_size = 0
        try:
            for file_path in directory.rglob('*'):
                if file_path.is_file():
                    total_size += file_path.stat().st_size
        except Exception as e:
            logger.error(f"Fehler beim Berechnen der Verzeichnisgröße: {e}")
        return total_size

# Beispiel-Nutzung
if __name__ == "__main__":
    downloader = ParallelDownloader(
        db_path="tiktok_scraper.db",
        downloads_dir="downloads",
        max_workers=4,
        max_concurrent=8
    )
    
    def progress_callback(progress, downloaded, failed):
        print(f"Fortschritt: {progress:.1f}% ({downloaded} erfolgreich, {failed} fehlgeschlagen)")
    
    # Lade Top-10 Videos herunter
    print("🚀 Starte Download der Top-10 Videos...")
    result = downloader.download_top_videos(top_n=10, progress_callback=progress_callback)
    
    print(f"\n📊 Download-Ergebnis:")
    print(f"✅ Erfolgreich: {result['downloaded_count']}")
    print(f"❌ Fehlgeschlagen: {result['failed_count']}")
    print(f"📈 Erfolgsrate: {result['success_rate']:.1%}")
    
    # Zeige Statistiken
    stats = downloader.get_download_stats()
    print(f"\n📈 Download-Statistiken:")
    print(f"Gesamt Videos: {stats['total_videos']}")
    print(f"Heruntergeladen: {stats['downloaded_videos']}")
    print(f"Download-Rate: {stats['download_rate']:.1%}")
    print(f"Verzeichnisgröße: {stats['downloads_dir_size'] / (1024**3):.2f} GB")
