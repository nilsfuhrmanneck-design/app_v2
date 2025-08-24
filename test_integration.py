#!/usr/bin/env python3
"""
Integration Tests für die TikTok Scraper Anwendung
Testet die Interaktion zwischen verschiedenen Komponenten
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

from scoring_minimal import ensure_db, score_item
from batch_processor import BatchProcessor, BatchConfig
from parallel_downloader import ParallelDownloader
from scheduler import Scheduler, ScheduleConfig
from ml_scoring_optimizer import MLScoringOptimizer, ScoringWeights
from score_visualization import ScoreVisualizer
from analyze_metadata import MetadataAnalyzer

class TestIntegration(unittest.TestCase):
    """Integration Tests für die gesamte Anwendung"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Verzeichnisse und Dateien
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db_path = os.path.join(self.temp_dir, "test_integration.db")
        self.temp_downloads_dir = os.path.join(self.temp_dir, "downloads")
        
        # Erstelle Test-Datenbank
        self._create_test_database()
        
        # Erstelle Test-Downloads-Verzeichnis
        os.makedirs(self.temp_downloads_dir, exist_ok=True)
        os.makedirs(os.path.join(self.temp_downloads_dir, "metadata"), exist_ok=True)
    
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
                score_z_anr REAL,
                score_z_cbr REAL,
                score_z_star REAL,
                age_bucket TEXT,
                follower_decile INTEGER,
                views_per_hour REAL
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
             1000, 5000, "user1", 100, 20, 10, "2024-01-01T12:00:00Z", 1.5, 0.8, 2.3, "<= 3h", 5, 500.0),
            ("test2", "https://tiktok.com/@user2/video/456", "2024-01-01T11:00:00Z", 
             5000, 10000, "user2", 500, 100, 50, "2024-01-01T12:00:00Z", 2.1, 1.2, 3.3, "<= 1h", 7, 5000.0),
            ("test3", "https://tiktok.com/@user3/video/789", "2024-01-01T09:00:00Z", 
             10000, 50000, "user3", 1000, 200, 100, "2024-01-01T12:00:00Z", 3.2, 2.1, 5.3, "<= 6h", 9, 1666.7),
        ]
        
        cursor.executemany("""
            INSERT INTO videos (video_id, url, create_time, views, followers, 
                               account_handle, likes, comments, shares, pulled_at, 
                               score_z_anr, score_z_cbr, score_z_star, age_bucket, 
                               follower_decile, views_per_hour)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, test_videos)
        
        cursor.executemany("""
            INSERT INTO videos_min (video_id, url, create_time, views, followers, 
                                   account_handle, likes, comments, shares, pulled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [(v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9]) for v in test_videos])
        
        conn.commit()
        conn.close()
    
    def test_scoring_to_batch_processing_integration(self):
        """Testet Integration zwischen Scoring und Batch-Processing"""
        # Initialisiere Komponenten
        batch_processor = BatchProcessor(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        # Teste Abruf gescorter Videos
        videos = batch_processor.get_scored_videos(min_score=2.0)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(videos, list)
        self.assertGreater(len(videos), 0)
        
        # Prüfe Video-Struktur
        for video in videos:
            self.assertIn('video_id', video)
            self.assertIn('url', video)
            self.assertIn('score_z_star', video)
            self.assertGreaterEqual(video['score_z_star'], 2.0)
    
    def test_batch_processing_to_downloader_integration(self):
        """Testet Integration zwischen Batch-Processing und Downloader"""
        # Initialisiere Komponenten
        batch_processor = BatchProcessor(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        downloader = ParallelDownloader(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        # Teste Workflow
        videos = batch_processor.get_scored_videos(min_score=2.0)
        
        # Prüfe ob Downloader Videos verarbeiten kann
        download_tasks = downloader.create_download_tasks(videos)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(download_tasks, list)
        self.assertEqual(len(download_tasks), len(videos))
        
        # Prüfe Task-Struktur
        for task in download_tasks:
            self.assertIn('video_id', task.__dict__)
            self.assertIn('url', task.__dict__)
            self.assertIn('author_username', task.__dict__)
            self.assertIn('score', task.__dict__)
    
    def test_scheduler_to_batch_processing_integration(self):
        """Testet Integration zwischen Scheduler und Batch-Processing"""
        # Initialisiere Komponenten
        scheduler = Scheduler(db_path=self.temp_db_path)
        
        batch_config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0,
            max_videos_to_download=5
        )
        
        schedule_config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            batch_config=batch_config
        )
        
        # Teste Job-Planung
        job_id = scheduler.schedule_job("test_integration_job", schedule_config)
        
        # Prüfe Ergebnisse
        self.assertIsNotNone(job_id)
        self.assertIn(job_id, scheduler.scheduled_jobs)
        
        # Teste Job-Ausführung
        result = scheduler.run_scheduled_job(job_id, schedule_config)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        self.assertIn('message', result)
    
    def test_ml_optimizer_to_scoring_integration(self):
        """Testet Integration zwischen ML-Optimizer und Scoring"""
        # Initialisiere Komponenten
        optimizer = MLScoringOptimizer(db_path=self.temp_db_path)
        
        # Teste Datenladen
        X, y = optimizer.load_training_data(lookback_days=30)
        
        # Prüfe Daten
        self.assertIsInstance(X, list)  # Oder numpy array je nach Implementation
        self.assertIsInstance(y, list)  # Oder numpy array je nach Implementation
        self.assertGreater(len(X), 0)
        self.assertEqual(len(X), len(y))
        
        # Teste Gewichtungs-Optimierung
        result = optimizer.optimize_weights(lookback_days=30, n_trials=2)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        
        if result['success']:
            self.assertIn('best_weights', result)
            self.assertIsInstance(result['best_weights'], ScoringWeights)
    
    def test_visualization_to_scoring_integration(self):
        """Testet Integration zwischen Visualisierung und Scoring"""
        # Initialisiere Komponenten
        visualizer = ScoreVisualizer(db_path=self.temp_db_path)
        
        # Teste Score-Statistiken
        stats = visualizer.get_score_statistics(lookback_days=30)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(stats, dict)
        self.assertIn('total_videos', stats)
        self.assertIn('mean_score', stats)
        self.assertIn('median_score', stats)
        self.assertIn('std_score', stats)
        
        # Teste Performance-Metriken
        metrics = visualizer.get_performance_metrics(lookback_days=30)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(metrics, dict)
        self.assertIn('engagement_rates', metrics)
        self.assertIn('views_per_hour', metrics)
        self.assertIn('creator_performance', metrics)
    
    def test_metadata_analyzer_to_downloader_integration(self):
        """Testet Integration zwischen Metadata-Analyzer und Downloader"""
        # Erstelle Test-Metadaten-Dateien
        metadata_dir = os.path.join(self.temp_downloads_dir, "metadata")
        
        test_metadata = {
            "video_id": "test_integration",
            "author_username": "testuser",
            "play_count": 1000,
            "digg_count": 100,
            "comment_count": 20,
            "share_count": 10,
            "raw_api_data": {
                "author": {"followerCount": 5000},
                "musicMeta": {"playCount": 50000}
            }
        }
        
        metadata_file = os.path.join(metadata_dir, "test_integration_metadata.json")
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(test_metadata, f, indent=2, ensure_ascii=False)
        
        # Initialisiere Metadata-Analyzer
        analyzer = MetadataAnalyzer(
            downloads_dir=self.temp_downloads_dir,
            db_path=self.temp_db_path
        )
        
        # Teste Metadaten-Analyse
        result = analyzer.analyze_all_videos(threshold=1.0)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(result, dict)
        self.assertIn('total_videos', result)
        self.assertIn('accepted_videos', result)
        self.assertIn('rejected_videos', result)
        self.assertIn('videos', result)
        
        # Prüfe ob Video gefunden wurde
        self.assertEqual(result['total_videos'], 1)
        self.assertGreaterEqual(result['accepted_videos'], 0)
    
    def test_complete_workflow_integration(self):
        """Testet den kompletten Workflow von Scoring bis Download"""
        # 1. Scoring
        conn = sqlite3.connect(self.temp_db_path)
        
        # Teste Scoring für neues Video
        new_video_data = {
            'video_id': 'workflow_test',
            'url': 'https://tiktok.com/@test/video/999',
            'create_time': '2024-01-01T10:00:00Z',
            'views': 5000,
            'followers': 15000,
            'account_handle': 'testuser',
            'likes': 300,
            'comments': 60,
            'shares': 30,
            'pulled_at': '2024-01-01T12:00:00Z'
        }
        
        score_result = score_item(conn, new_video_data)
        conn.close()
        
        # Prüfe Scoring-Ergebnis
        self.assertIsInstance(score_result, dict)
        self.assertIn('score_z_star', score_result)
        self.assertIn('components', score_result)
        
        # 2. Batch-Processing
        batch_processor = BatchProcessor(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        videos = batch_processor.get_scored_videos(min_score=1.0)
        
        # Prüfe ob neues Video gefunden wurde
        video_ids = [v['video_id'] for v in videos]
        self.assertIn('workflow_test', video_ids)
        
        # 3. Downloader
        downloader = ParallelDownloader(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        download_tasks = downloader.create_download_tasks(videos)
        
        # Prüfe Download-Tasks
        self.assertIsInstance(download_tasks, list)
        self.assertGreater(len(download_tasks), 0)
        
        # 4. Visualisierung
        visualizer = ScoreVisualizer(db_path=self.temp_db_path)
        
        stats = visualizer.get_score_statistics(lookback_days=30)
        
        # Prüfe Statistiken
        self.assertIsInstance(stats, dict)
        self.assertIn('total_videos', stats)
        self.assertGreater(stats['total_videos'], 0)
    
    def test_error_propagation_integration(self):
        """Testet Fehlerfortpflanzung zwischen Komponenten"""
        # Teste mit ungültiger Datenbank
        invalid_db_path = "/invalid/path/database.db"
        
        # Initialisiere Komponenten mit ungültiger Datenbank
        batch_processor = BatchProcessor(
            db_path=invalid_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        downloader = ParallelDownloader(
            db_path=invalid_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        visualizer = ScoreVisualizer(db_path=invalid_db_path)
        
        # Teste ob Komponenten mit Fehlern umgehen können
        try:
            videos = batch_processor.get_scored_videos()
            self.assertIsInstance(videos, list)
        except Exception as e:
            self.fail(f"BatchProcessor sollte mit Datenbankfehlern umgehen können: {e}")
        
        try:
            videos = downloader.get_videos_for_download()
            self.assertIsInstance(videos, list)
        except Exception as e:
            self.fail(f"ParallelDownloader sollte mit Datenbankfehlern umgehen können: {e}")
        
        try:
            stats = visualizer.get_score_statistics()
            self.assertIsInstance(stats, dict)
        except Exception as e:
            self.fail(f"ScoreVisualizer sollte mit Datenbankfehlern umgehen können: {e}")
    
    def test_performance_integration(self):
        """Testet Performance-Integration zwischen Komponenten"""
        # Teste Performance des kompletten Workflows
        start_time = time.time()
        
        # 1. Scoring
        conn = sqlite3.connect(self.temp_db_path)
        video_data = {
            'video_id': 'perf_test',
            'url': 'https://tiktok.com/@test/video/999',
            'create_time': '2024-01-01T10:00:00Z',
            'views': 1000,
            'followers': 5000,
            'account_handle': 'testuser',
            'likes': 100,
            'comments': 20,
            'shares': 10,
            'pulled_at': '2024-01-01T12:00:00Z'
        }
        
        score_result = score_item(conn, video_data)
        conn.close()
        
        # 2. Batch-Processing
        batch_processor = BatchProcessor(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        videos = batch_processor.get_scored_videos(min_score=1.0)
        
        # 3. Downloader
        downloader = ParallelDownloader(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        download_tasks = downloader.create_download_tasks(videos)
        
        # 4. Visualisierung
        visualizer = ScoreVisualizer(db_path=self.temp_db_path)
        stats = visualizer.get_score_statistics(lookback_days=30)
        
        end_time = time.time()
        
        # Prüfe Performance
        total_time = end_time - start_time
        self.assertLess(total_time, 10.0)  # Sollte unter 10 Sekunden sein
        
        # Prüfe Ergebnisse
        self.assertIsInstance(score_result, dict)
        self.assertIsInstance(videos, list)
        self.assertIsInstance(download_tasks, list)
        self.assertIsInstance(stats, dict)
    
    def test_data_consistency_integration(self):
        """Testet Datenkonsistenz zwischen Komponenten"""
        # Teste ob alle Komponenten die gleichen Daten verwenden
        
        # 1. Scoring
        conn = sqlite3.connect(self.temp_db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM videos")
        video_count_before = cursor.fetchone()[0]
        conn.close()
        
        # 2. Batch-Processing
        batch_processor = BatchProcessor(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        videos = batch_processor.get_scored_videos(min_score=0.0)
        
        # 3. Downloader
        downloader = ParallelDownloader(
            db_path=self.temp_db_path,
            downloads_dir=self.temp_downloads_dir
        )
        
        downloader_videos = downloader.get_videos_for_download(min_score=0.0)
        
        # 4. Visualisierung
        visualizer = ScoreVisualizer(db_path=self.temp_db_path)
        stats = visualizer.get_score_statistics(lookback_days=30)
        
        # Prüfe Datenkonsistenz
        self.assertEqual(len(videos), video_count_before)
        self.assertEqual(len(downloader_videos), video_count_before)
        self.assertEqual(stats['total_videos'], video_count_before)
        
        # Prüfe ob alle Komponenten die gleichen Video-IDs haben
        batch_video_ids = set(v['video_id'] for v in videos)
        downloader_video_ids = set(v['video_id'] for v in downloader_videos)
        
        self.assertEqual(batch_video_ids, downloader_video_ids)
    
    def test_configuration_integration(self):
        """Testet Konfigurations-Integration zwischen Komponenten"""
        # Teste ob Konfigurationen zwischen Komponenten konsistent sind
        
        # Erstelle Batch-Konfiguration
        batch_config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0,
            max_videos_to_download=10,
            max_workers=4,
            max_concurrent=8
        )
        
        # Teste Konfigurations-Konvertierung
        config_dict = batch_config.to_dict()
        restored_config = BatchConfig.from_dict(config_dict)
        
        # Prüfe Konfigurations-Konsistenz
        self.assertEqual(batch_config.api_token, restored_config.api_token)
        self.assertEqual(batch_config.hashtags, restored_config.hashtags)
        self.assertEqual(batch_config.min_score_threshold, restored_config.min_score_threshold)
        self.assertEqual(batch_config.max_videos_to_download, restored_config.max_videos_to_download)
        self.assertEqual(batch_config.max_workers, restored_config.max_workers)
        self.assertEqual(batch_config.max_concurrent, restored_config.max_concurrent)
        
        # Teste Scheduler-Konfiguration
        schedule_config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            batch_config=batch_config
        )
        
        schedule_dict = schedule_config.to_dict()
        restored_schedule = ScheduleConfig.from_dict(schedule_dict)
        
        # Prüfe Scheduler-Konfigurations-Konsistenz
        self.assertEqual(schedule_config.schedule_type, restored_schedule.schedule_type)
        self.assertEqual(schedule_config.time, restored_schedule.time)
        self.assertEqual(schedule_config.batch_config.api_token, restored_schedule.batch_config.api_token)


if __name__ == '__main__':
    unittest.main()
