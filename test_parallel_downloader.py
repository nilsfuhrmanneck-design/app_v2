#!/usr/bin/env python3
"""
Tests für das parallel_downloader.py Modul
Testet parallele Download-Funktionen und YT-DLP Integration
"""

import unittest
import tempfile
import os
import sqlite3
import json
import time
from unittest.mock import patch, MagicMock, Mock, AsyncMock
import sys
import os
from pathlib import Path
import asyncio

# Füge src zum Python-Pfad hinzu
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from parallel_downloader import ParallelDownloader, DownloadTask

class TestDownloadTask(unittest.TestCase):
    """Test-Klasse für DownloadTask"""
    
    def test_download_task_creation(self):
        """Testet DownloadTask-Erstellung"""
        task = DownloadTask(
            video_id="test123",
            url="https://tiktok.com/@user/video/123",
            author_username="testuser",
            score=3.5,
            priority=10
        )
        
        self.assertEqual(task.video_id, "test123")
        self.assertEqual(task.url, "https://tiktok.com/@user/video/123")
        self.assertEqual(task.author_username, "testuser")
        self.assertEqual(task.score, 3.5)
        self.assertEqual(task.priority, 10)
    
    def test_download_task_comparison(self):
        """Testet DownloadTask-Vergleich für Priority Queue"""
        task1 = DownloadTask("test1", "url1", "user1", 2.0, 5)
        task2 = DownloadTask("test2", "url2", "user2", 3.0, 10)
        task3 = DownloadTask("test3", "url3", "user3", 1.0, 3)
        
        # Höhere Priorität sollte "kleiner" sein (für Priority Queue)
        self.assertLess(task2, task1)  # 10 < 5
        self.assertLess(task1, task3)  # 5 < 3
        self.assertLess(task2, task3)  # 10 < 3
    
    def test_download_task_defaults(self):
        """Testet DownloadTask-Standardwerte"""
        task = DownloadTask(
            video_id="test123",
            url="https://tiktok.com/@user/video/123",
            author_username="testuser",
            score=2.5
        )
        
        self.assertEqual(task.priority, 0)  # Standard-Priorität


class TestParallelDownloader(unittest.TestCase):
    """Test-Klasse für ParallelDownloader"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Verzeichnisse und Dateien
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db_path = os.path.join(self.temp_dir, "test_downloader.db")
        self.temp_downloads_dir = os.path.join(self.temp_dir, "downloads")
        
        # Erstelle Test-Datenbank
        self._create_test_database()
        
        # Initialisiere ParallelDownloader
        self.downloader = ParallelDownloader(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir,
            max_workers=2,
            max_concurrent=4
        )
    
    def tearDown(self):
        """Cleanup nach jedem Test"""
        # Cleanup temporäre Dateien
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def _create_test_database(self):
        """Erstellt Test-Datenbank mit Beispieldaten"""
        conn = sqlite3.connect(self.temp_db_path)
        cursor = conn.cursor()
        
        # Erstelle Tabellen
        cursor.executescript("""
            CREATE TABLE IF NOT EXISTS videos (
                video_id TEXT PRIMARY KEY,
                url TEXT,
                create_time TEXT,
                views INTEGER,
                followers INTEGER,
                account_handle TEXT,
                likes INTEGER,
                comments INTEGER,
                shares INTEGER,
                pulled_at TEXT,
                score_z_star REAL
            );
        """)
        
        # Füge Test-Videos hinzu
        test_videos = [
            ("test1", "https://tiktok.com/@user1/video/123", "2024-01-01T10:00:00Z", 
             1000, 5000, "user1", 100, 20, 10, "2024-01-01T12:00:00Z", 2.5),
            ("test2", "https://tiktok.com/@user2/video/456", "2024-01-01T11:00:00Z", 
             5000, 10000, "user2", 500, 100, 50, "2024-01-01T12:00:00Z", 3.2),
            ("test3", "https://tiktok.com/@user3/video/789", "2024-01-01T09:00:00Z", 
             10000, 50000, "user3", 1000, 200, 100, "2024-01-01T12:00:00Z", 4.1),
        ]
        
        cursor.executemany("""
            INSERT INTO videos (video_id, url, create_time, views, followers, 
                               account_handle, likes, comments, shares, pulled_at, score_z_star)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, test_videos)
        
        conn.commit()
        conn.close()
    
    def test_parallel_downloader_initialization(self):
        """Testet ParallelDownloader-Initialisierung"""
        self.assertIsNotNone(self.downloader)
        self.assertEqual(self.downloader.db_path, self.temp_db_path)
        self.assertEqual(str(self.downloader.downloads_dir), self.temp_downloads_dir)
        self.assertEqual(self.downloader.max_workers, 2)
        self.assertEqual(self.downloader.max_concurrent, 4)
        self.assertEqual(self.downloader.total_videos, 0)
        self.assertEqual(self.downloader.downloaded_count, 0)
        self.assertEqual(self.downloader.failed_count, 0)
    
    def test_ydl_opts_configuration(self):
        """Testet YT-DLP Konfiguration"""
        ydl_opts = self.downloader.ydl_opts
        
        # Prüfe wichtige YT-DLP Optionen
        self.assertEqual(ydl_opts['format'], 'best[height<=1080]/best')
        self.assertIn('%(id)s.%(ext)s', ydl_opts['outtmpl'])
        self.assertFalse(ydl_opts['writesubtitles'])
        self.assertFalse(ydl_opts['writeautomaticsub'])
        self.assertTrue(ydl_opts['ignoreerrors'])
        self.assertTrue(ydl_opts['no_warnings'])
        self.assertTrue(ydl_opts['quiet'])
        self.assertFalse(ydl_opts['extractaudio'])
        self.assertTrue(ydl_opts['keepvideo'])
        self.assertTrue(ydl_opts['writethumbnail'])
        self.assertTrue(ydl_opts['writedescription'])
        self.assertTrue(ydl_opts['writeinfojson'])
        self.assertTrue(ydl_opts['writemetadata'])
        self.assertTrue(ydl_opts['embedmetadata'])
        self.assertTrue(ydl_opts['addmetadata'])
        self.assertTrue(ydl_opts['geo_bypass'])
    
    def test_get_videos_for_download(self):
        """Testet Abruf von Videos für Download"""
        # Teste mit verschiedenen Schwellenwerten
        videos_high_threshold = self.downloader.get_videos_for_download(min_score=4.0, max_videos=10)
        videos_low_threshold = self.downloader.get_videos_for_download(min_score=2.0, max_videos=10)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(videos_high_threshold, list)
        self.assertIsInstance(videos_low_threshold, list)
        
        # Mit höherem Schwellenwert sollten weniger Videos zurückgegeben werden
        self.assertLessEqual(len(videos_high_threshold), len(videos_low_threshold))
        
        # Prüfe Video-Struktur
        if videos_low_threshold:
            video = videos_low_threshold[0]
            self.assertIn('video_id', video)
            self.assertIn('url', video)
            self.assertIn('score_z_star', video)
            self.assertIn('account_handle', video)
    
    @patch('parallel_downloader.yt_dlp.YoutubeDL')
    def test_download_single_video(self, mock_ydl):
        """Testet Download eines einzelnen Videos"""
        # Mock YoutubeDL
        mock_ydl_instance = Mock()
        mock_ydl_instance.download.return_value = 0  # Erfolg
        mock_ydl.return_value = mock_ydl_instance
        
        # Teste Download
        task = DownloadTask(
            video_id="test123",
            url="https://tiktok.com/@user/video/123",
            author_username="testuser",
            score=3.0
        )
        
        result = self.downloader.download_single_video(task)
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        self.assertIn('video_id', result)
        self.assertIn('file_path', result)
        self.assertIn('error', result)
        
        # Prüfe ob YoutubeDL aufgerufen wurde
        mock_ydl_instance.download.assert_called_once()
    
    @patch('parallel_downloader.yt_dlp.YoutubeDL')
    def test_download_single_video_failure(self, mock_ydl):
        """Testet Download-Fehler"""
        # Mock YoutubeDL mit Fehler
        mock_ydl_instance = Mock()
        mock_ydl_instance.download.side_effect = Exception("Download failed")
        mock_ydl.return_value = mock_ydl_instance
        
        # Teste Download mit Fehler
        task = DownloadTask(
            video_id="test123",
            url="https://tiktok.com/@user/video/123",
            author_username="testuser",
            score=3.0
        )
        
        result = self.downloader.download_single_video(task)
        
        # Prüfe Ergebnis
        self.assertFalse(result['success'])
        self.assertIsNotNone(result['error'])
        self.assertEqual(result['video_id'], "test123")
    
    @patch('parallel_downloader.yt_dlp.YoutubeDL')
    def test_download_videos(self, mock_ydl):
        """Testet parallele Downloads"""
        # Mock YoutubeDL
        mock_ydl_instance = Mock()
        mock_ydl_instance.download.return_value = 0  # Erfolg
        mock_ydl.return_value = mock_ydl_instance
        
        # Teste parallele Downloads
        result = self.downloader.download_videos(
            min_score=2.0,
            max_videos=3,
            progress_callback=None
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('successful', result)
        self.assertIn('failed', result)
        self.assertIn('total', result)
        self.assertIn('processing_time', result)
        
        # Prüfe ob Downloads ausgeführt wurden
        self.assertGreater(mock_ydl_instance.download.call_count, 0)
    
    def test_create_download_tasks(self):
        """Testet Erstellung von Download-Tasks"""
        videos = [
            {
                'video_id': 'test1',
                'url': 'https://tiktok.com/@user1/video/123',
                'account_handle': 'user1',
                'score_z_star': 2.5
            },
            {
                'video_id': 'test2',
                'url': 'https://tiktok.com/@user2/video/456',
                'account_handle': 'user2',
                'score_z_star': 3.2
            }
        ]
        
        tasks = self.downloader.create_download_tasks(videos)
        
        # Prüfe Tasks
        self.assertEqual(len(tasks), 2)
        self.assertIsInstance(tasks[0], DownloadTask)
        self.assertEqual(tasks[0].video_id, 'test1')
        self.assertEqual(tasks[1].video_id, 'test2')
        
        # Prüfe Prioritäten (höhere Scores = höhere Prioritäten)
        self.assertGreater(tasks[1].priority, tasks[0].priority)
    
    def test_save_metadata(self):
        """Testet Metadaten-Speicherung"""
        video_data = {
            'video_id': 'test123',
            'url': 'https://tiktok.com/@user/video/123',
            'account_handle': 'testuser',
            'score_z_star': 3.0,
            'views': 1000,
            'likes': 100,
            'comments': 20,
            'shares': 10
        }
        
        # Teste Metadaten-Speicherung
        metadata_path = self.downloader.save_metadata(video_data)
        
        # Prüfe ob Datei erstellt wurde
        self.assertTrue(os.path.exists(metadata_path))
        
        # Prüfe Metadaten-Inhalt
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        
        self.assertEqual(metadata['video_id'], 'test123')
        self.assertEqual(metadata['url'], 'https://tiktok.com/@user/video/123')
        self.assertEqual(metadata['account_handle'], 'testuser')
        self.assertEqual(metadata['score_z_star'], 3.0)
    
    def test_update_download_status(self):
        """Testet Download-Status-Updates"""
        # Teste erfolgreichen Download
        self.downloader.update_download_status('test123', success=True)
        self.assertIn('test123', self.downloader.downloaded_videos)
        self.assertEqual(self.downloader.downloaded_count, 1)
        
        # Teste fehlgeschlagenen Download
        self.downloader.update_download_status('test456', success=False, error="Test error")
        self.assertEqual(self.downloader.failed_count, 1)
        self.assertEqual(len(self.downloader.failed_downloads), 1)
        self.assertEqual(self.downloader.failed_downloads[0]['video_id'], 'test456')
        self.assertEqual(self.downloader.failed_downloads[0]['error'], 'Test error')
    
    def test_get_download_statistics(self):
        """Testet Download-Statistiken"""
        # Simuliere einige Downloads
        self.downloader.update_download_status('test1', success=True)
        self.downloader.update_download_status('test2', success=True)
        self.downloader.update_download_status('test3', success=False, error="Error")
        
        stats = self.downloader.get_download_statistics()
        
        # Prüfe Statistiken
        self.assertIsInstance(stats, dict)
        self.assertEqual(stats['total_downloads'], 3)
        self.assertEqual(stats['successful_downloads'], 2)
        self.assertEqual(stats['failed_downloads'], 1)
        self.assertEqual(stats['success_rate'], 2/3)
    
    def test_cleanup_failed_downloads(self):
        """Testet Bereinigung fehlgeschlagener Downloads"""
        # Füge fehlgeschlagene Downloads hinzu
        self.downloader.failed_downloads = [
            {'video_id': 'test1', 'error': 'Error 1'},
            {'video_id': 'test2', 'error': 'Error 2'},
            {'video_id': 'test3', 'error': 'Error 3'}
        ]
        self.downloader.failed_count = 3
        
        # Teste Bereinigung
        self.downloader.cleanup_failed_downloads()
        
        # Prüfe ob Liste geleert wurde
        self.assertEqual(len(self.downloader.failed_downloads), 0)
        self.assertEqual(self.downloader.failed_count, 0)
    
    def test_validate_video_url(self):
        """Testet Video-URL-Validierung"""
        # Gültige URLs
        valid_urls = [
            "https://tiktok.com/@user/video/1234567890123456789",
            "https://www.tiktok.com/@user/video/1234567890123456789",
            "https://vm.tiktok.com/abcdef/",
            "https://vt.tiktok.com/abcdef/"
        ]
        
        for url in valid_urls:
            self.assertTrue(self.downloader.validate_video_url(url))
        
        # Ungültige URLs
        invalid_urls = [
            "https://youtube.com/watch?v=123",
            "https://instagram.com/p/123",
            "invalid-url",
            "",
            None
        ]
        
        for url in invalid_urls:
            self.assertFalse(self.downloader.validate_video_url(url))
    
    def test_error_handling(self):
        """Testet Fehlerbehandlung"""
        # Teste mit ungültiger Datenbank
        invalid_downloader = ParallelDownloader(
            db_path="/invalid/path/database.db",
            downloads_dir=self.temp_downloads_dir
        )
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            videos = invalid_downloader.get_videos_for_download()
            self.assertIsInstance(videos, list)
        except Exception as e:
            self.fail(f"get_videos_for_download sollte keine Exception werfen: {e}")
    
    @patch('parallel_downloader.yt_dlp.YoutubeDL')
    def test_concurrent_download_limits(self, mock_ydl):
        """Testet gleichzeitige Download-Limits"""
        # Mock YoutubeDL
        mock_ydl_instance = Mock()
        mock_ydl_instance.download.return_value = 0
        mock_ydl.return_value = mock_ydl_instance
        
        # Teste mit vielen Videos
        result = self.downloader.download_videos(
            min_score=1.0,
            max_videos=10,
            progress_callback=None
        )
        
        # Prüfe ob Downloads ausgeführt wurden
        self.assertGreater(mock_ydl_instance.download.call_count, 0)
        
        # Prüfe ob nicht mehr als max_concurrent gleichzeitig
        # (Dies ist schwer zu testen, aber wir können prüfen ob es funktioniert)
        self.assertIsInstance(result, dict)
        self.assertIn('successful', result)
        self.assertIn('failed', result)
    
    def test_performance_monitoring(self):
        """Testet Performance-Monitoring"""
        # Teste Performance-Tracking
        start_time = time.time()
        
        # Simuliere Downloads
        with patch('parallel_downloader.yt_dlp.YoutubeDL') as mock_ydl:
            mock_ydl_instance = Mock()
            mock_ydl_instance.download.return_value = 0
            mock_ydl.return_value = mock_ydl_instance
            
            result = self.downloader.download_videos(
                min_score=2.0,
                max_videos=2,
                progress_callback=None
            )
        
        end_time = time.time()
        
        # Prüfe Performance-Metriken
        self.assertIn('processing_time', result)
        self.assertGreater(result['processing_time'], 0)
        self.assertLess(result['processing_time'], end_time - start_time + 1)  # Toleranz


if __name__ == '__main__':
    unittest.main()
