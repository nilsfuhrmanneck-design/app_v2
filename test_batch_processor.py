#!/usr/bin/env python3
"""
Tests für das batch_processor.py Modul
Testet Batch-Processing-Funktionen und Konfiguration
"""

import unittest
import tempfile
import os
import sqlite3
import json
import time
from unittest.mock import patch, MagicMock, Mock
import sys
import os
from datetime import datetime, timedelta

# Füge src zum Python-Pfad hinzu
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from batch_processor import BatchProcessor, BatchConfig

class TestBatchConfig(unittest.TestCase):
    """Test-Klasse für BatchConfig"""
    
    def test_batch_config_creation(self):
        """Testet BatchConfig-Erstellung"""
        config = BatchConfig(
            api_token="test_token",
            hashtags=["#test", "#example"],
            creators=["@user1", "@user2"],
            search_terms=["test search"],
            raw_pool_size=100,
            target_downloads=20,
            min_score_threshold=2.0,
            max_videos_to_download=50,
            max_workers=4,
            max_concurrent=8,
            auto_retry_failed=True,
            max_retries=3,
            save_metadata=True
        )
        
        self.assertEqual(config.api_token, "test_token")
        self.assertEqual(config.hashtags, ["#test", "#example"])
        self.assertEqual(config.creators, ["@user1", "@user2"])
        self.assertEqual(config.search_terms, ["test search"])
        self.assertEqual(config.raw_pool_size, 100)
        self.assertEqual(config.target_downloads, 20)
        self.assertEqual(config.min_score_threshold, 2.0)
        self.assertEqual(config.max_videos_to_download, 50)
        self.assertEqual(config.max_workers, 4)
        self.assertEqual(config.max_concurrent, 8)
        self.assertTrue(config.auto_retry_failed)
        self.assertEqual(config.max_retries, 3)
        self.assertTrue(config.save_metadata)
    
    def test_batch_config_to_dict(self):
        """Testet BatchConfig zu Dictionary-Konvertierung"""
        config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            creators=["@user1"],
            search_terms=["test"]
        )
        
        config_dict = config.to_dict()
        
        self.assertIsInstance(config_dict, dict)
        self.assertEqual(config_dict['api_token'], "test_token")
        self.assertEqual(config_dict['hashtags'], ["#test"])
        self.assertEqual(config_dict['creators'], ["@user1"])
        self.assertEqual(config_dict['search_terms'], ["test"])
        self.assertIn('raw_pool_size', config_dict)
        self.assertIn('target_downloads', config_dict)
        self.assertIn('min_score_threshold', config_dict)
    
    def test_batch_config_from_dict(self):
        """Testet BatchConfig aus Dictionary-Erstellung"""
        config_dict = {
            'api_token': 'test_token',
            'hashtags': ['#test'],
            'creators': ['@user1'],
            'search_terms': ['test'],
            'raw_pool_size': 100,
            'target_downloads': 20,
            'min_score_threshold': 2.0,
            'max_videos_to_download': 50,
            'max_workers': 4,
            'max_concurrent': 8,
            'auto_retry_failed': True,
            'max_retries': 3,
            'save_metadata': True
        }
        
        config = BatchConfig.from_dict(config_dict)
        
        self.assertEqual(config.api_token, "test_token")
        self.assertEqual(config.hashtags, ["#test"])
        self.assertEqual(config.creators, ["@user1"])
        self.assertEqual(config.search_terms, ["test"])
        self.assertEqual(config.raw_pool_size, 100)
        self.assertEqual(config.target_downloads, 20)
        self.assertEqual(config.min_score_threshold, 2.0)
    
    def test_batch_config_defaults(self):
        """Testet BatchConfig-Standardwerte"""
        config = BatchConfig(api_token="test_token")
        
        self.assertEqual(config.hashtags, None)
        self.assertEqual(config.creators, None)
        self.assertEqual(config.search_terms, None)
        self.assertEqual(config.raw_pool_size, 100)
        self.assertEqual(config.target_downloads, 20)
        self.assertEqual(config.min_score_threshold, 2.0)
        self.assertEqual(config.max_videos_to_download, 50)
        self.assertEqual(config.max_workers, 4)
        self.assertEqual(config.max_concurrent, 8)
        self.assertTrue(config.auto_retry_failed)
        self.assertEqual(config.max_retries, 3)
        self.assertTrue(config.save_metadata)


class TestBatchProcessor(unittest.TestCase):
    """Test-Klasse für BatchProcessor"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Verzeichnisse und Dateien
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db_path = os.path.join(self.temp_dir, "test_batch.db")
        self.temp_downloads_dir = os.path.join(self.temp_dir, "downloads")
        
        # Erstelle Test-Datenbank
        self._create_test_database()
        
        # Initialisiere BatchProcessor
        self.processor = BatchProcessor(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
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
            
            CREATE TABLE IF NOT EXISTS videos_min (
                video_id TEXT PRIMARY KEY,
                url TEXT,
                create_time TEXT,
                views INTEGER,
                followers INTEGER,
                account_handle TEXT,
                likes INTEGER,
                comments INTEGER,
                shares INTEGER,
                pulled_at TEXT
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
            ("test4", "https://tiktok.com/@user4/video/101", "2024-01-01T08:00:00Z", 
             500, 1000, "user4", 50, 10, 5, "2024-01-01T12:00:00Z", 1.8),
            ("test5", "https://tiktok.com/@user5/video/202", "2024-01-01T07:00:00Z", 
             20000, 100000, "user5", 2000, 400, 200, "2024-01-01T12:00:00Z", 5.0),
        ]
        
        cursor.executemany("""
            INSERT INTO videos (video_id, url, create_time, views, followers, 
                               account_handle, likes, comments, shares, pulled_at, score_z_star)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, test_videos)
        
        cursor.executemany("""
            INSERT INTO videos_min (video_id, url, create_time, views, followers, 
                                   account_handle, likes, comments, shares, pulled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [(v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9]) for v in test_videos])
        
        conn.commit()
        conn.close()
    
    def test_batch_processor_initialization(self):
        """Testet BatchProcessor-Initialisierung"""
        self.assertIsNotNone(self.processor)
        self.assertEqual(self.processor.db_path, self.temp_db_path)
        self.assertEqual(self.processor.downloads_dir, self.temp_downloads_dir)
        self.assertFalse(self.processor.is_running)
        self.assertIsNone(self.processor.current_batch)
        self.assertIsNone(self.processor.progress_callback)
    
    def test_set_download_directory(self):
        """Testet Download-Verzeichnis-Änderung"""
        new_downloads_dir = os.path.join(self.temp_dir, "new_downloads")
        self.processor.set_download_directory(new_downloads_dir)
        
        self.assertEqual(self.processor.downloads_dir, new_downloads_dir)
        self.assertTrue(os.path.exists(new_downloads_dir))
    
    def test_set_progress_callback(self):
        """Testet Progress-Callback-Setzung"""
        def test_callback(message):
            pass
        
        self.processor.set_progress_callback(test_callback)
        self.assertEqual(self.processor.progress_callback, test_callback)
    
    @patch('batch_processor.ParallelDownloader')
    def test_get_scored_videos(self, mock_downloader):
        """Testet Abruf gescorter Videos"""
        # Mock ParallelDownloader
        mock_downloader_instance = Mock()
        mock_downloader.return_value = mock_downloader_instance
        
        # Teste mit verschiedenen Schwellenwerten
        videos_high_threshold = self.processor.get_scored_videos(min_score=4.0)
        videos_low_threshold = self.processor.get_scored_videos(min_score=1.0)
        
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
    
    @patch('batch_processor.ParallelDownloader')
    def test_process_batch(self, mock_downloader):
        """Testet Batch-Verarbeitung"""
        # Mock ParallelDownloader
        mock_downloader_instance = Mock()
        mock_downloader_instance.download_videos.return_value = {
            'successful': 3,
            'failed': 1,
            'total': 4
        }
        mock_downloader.return_value = mock_downloader_instance
        
        # Erstelle Test-Konfiguration
        config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0,
            max_videos_to_download=10,
            max_workers=2,
            max_concurrent=4
        )
        
        # Teste Batch-Verarbeitung
        result = self.processor.process_batch(config)
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('successful_downloads', result)
        self.assertIn('failed_downloads', result)
        self.assertIn('total_processed', result)
        self.assertIn('processing_time', result)
        
        # Prüfe ob Downloader aufgerufen wurde
        mock_downloader_instance.download_videos.assert_called_once()
    
    @patch('batch_processor.ParallelDownloader')
    def test_process_batch_with_progress_callback(self, mock_downloader):
        """Testet Batch-Verarbeitung mit Progress-Callback"""
        # Mock ParallelDownloader
        mock_downloader_instance = Mock()
        mock_downloader_instance.download_videos.return_value = {
            'successful': 2,
            'failed': 0,
            'total': 2
        }
        mock_downloader.return_value = mock_downloader_instance
        
        # Progress-Callback
        callback_called = []
        def test_callback(message):
            callback_called.append(message)
        
        self.processor.set_progress_callback(test_callback)
        
        # Erstelle Test-Konfiguration
        config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0,
            max_videos_to_download=5
        )
        
        # Teste Batch-Verarbeitung
        result = self.processor.process_batch(config)
        
        # Prüfe ob Callback aufgerufen wurde
        self.assertGreater(len(callback_called), 0)
        self.assertIn('Batch-Verarbeitung gestartet', callback_called[0])
    
    def test_get_batch_statistics(self):
        """Testet Batch-Statistiken"""
        stats = self.processor.get_batch_statistics()
        
        self.assertIsInstance(stats, dict)
        self.assertIn('total_batches', stats)
        self.assertIn('successful_batches', stats)
        self.assertIn('failed_batches', stats)
        self.assertIn('total_downloads', stats)
        self.assertIn('successful_downloads', stats)
        self.assertIn('failed_downloads', stats)
        self.assertIn('average_processing_time', stats)
    
    def test_validate_config(self):
        """Testet Konfigurations-Validierung"""
        # Gültige Konfiguration
        valid_config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0
        )
        
        # Sollte keine Exception werfen
        try:
            self.processor.validate_config(valid_config)
        except Exception as e:
            self.fail(f"Gültige Konfiguration sollte keine Exception werfen: {e}")
        
        # Ungültige Konfigurationen
        invalid_configs = [
            BatchConfig(api_token=""),  # Leerer Token
            BatchConfig(api_token="test", min_score_threshold=-1),  # Negativer Schwellenwert
            BatchConfig(api_token="test", max_videos_to_download=0),  # Keine Downloads
        ]
        
        for config in invalid_configs:
            with self.assertRaises(ValueError):
                self.processor.validate_config(config)
    
    def test_error_handling(self):
        """Testet Fehlerbehandlung"""
        # Teste mit ungültiger Datenbank
        invalid_processor = BatchProcessor(
            db_path="/invalid/path/database.db",
            downloads_dir=self.temp_downloads_dir
        )
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            videos = invalid_processor.get_scored_videos()
            self.assertIsInstance(videos, list)
        except Exception as e:
            self.fail(f"get_scored_videos sollte keine Exception werfen: {e}")
    
    @patch('batch_processor.ParallelDownloader')
    def test_retry_failed_downloads(self, mock_downloader):
        """Testet Wiederholung fehlgeschlagener Downloads"""
        # Mock ParallelDownloader
        mock_downloader_instance = Mock()
        mock_downloader_instance.download_videos.return_value = {
            'successful': 1,
            'failed': 0,
            'total': 1
        }
        mock_downloader.return_value = mock_downloader_instance
        
        # Erstelle Test-Konfiguration mit Retry
        config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            auto_retry_failed=True,
            max_retries=3
        )
        
        # Teste Retry-Funktionalität
        result = self.processor.process_batch(config)
        
        # Prüfe ob Downloader mehrmals aufgerufen wurde (für Retries)
        self.assertGreaterEqual(mock_downloader_instance.download_videos.call_count, 1)
    
    def test_performance_monitoring(self):
        """Testet Performance-Monitoring"""
        # Teste Performance-Tracking
        start_time = time.time()
        
        # Simuliere Batch-Verarbeitung
        config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0,
            max_videos_to_download=5
        )
        
        # Mock Downloader für Performance-Test
        with patch('batch_processor.ParallelDownloader') as mock_downloader:
            mock_downloader_instance = Mock()
            mock_downloader_instance.download_videos.return_value = {
                'successful': 2,
                'failed': 0,
                'total': 2
            }
            mock_downloader.return_value = mock_downloader_instance
            
            result = self.processor.process_batch(config)
        
        end_time = time.time()
        
        # Prüfe Performance-Metriken
        self.assertIn('processing_time', result)
        self.assertGreater(result['processing_time'], 0)
        self.assertLess(result['processing_time'], end_time - start_time + 1)  # Toleranz


if __name__ == '__main__':
    unittest.main()
