#!/usr/bin/env python3
"""
Tests für das scheduler.py Modul
Testet Scheduling-Funktionen und automatische Batch-Verarbeitung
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

from scheduler import Scheduler, ScheduleConfig

class TestScheduleConfig(unittest.TestCase):
    """Test-Klasse für ScheduleConfig"""
    
    def test_schedule_config_creation(self):
        """Testet ScheduleConfig-Erstellung"""
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0
        )
        
        config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            days=["monday", "wednesday", "friday"],
            interval_hours=24,
            batch_config=batch_config,
            email_notifications=True,
            email_recipients=["test@example.com"],
            smtp_server="smtp.gmail.com",
            smtp_port=587,
            smtp_username="test@gmail.com",
            smtp_password="password123",
            auto_cleanup=True,
            cleanup_days=30
        )
        
        self.assertEqual(config.schedule_type, "daily")
        self.assertEqual(config.time, "14:30")
        self.assertEqual(config.days, ["monday", "wednesday", "friday"])
        self.assertEqual(config.interval_hours, 24)
        self.assertEqual(config.batch_config, batch_config)
        self.assertTrue(config.email_notifications)
        self.assertEqual(config.email_recipients, ["test@example.com"])
        self.assertEqual(config.smtp_server, "smtp.gmail.com")
        self.assertEqual(config.smtp_port, 587)
        self.assertEqual(config.smtp_username, "test@gmail.com")
        self.assertEqual(config.smtp_password, "password123")
        self.assertTrue(config.auto_cleanup)
        self.assertEqual(config.cleanup_days, 30)
    
    def test_schedule_config_to_dict(self):
        """Testet ScheduleConfig zu Dictionary-Konvertierung"""
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(api_token="test_token")
        
        config = ScheduleConfig(
            schedule_type="weekly",
            time="09:00",
            days=["monday", "friday"],
            batch_config=batch_config,
            email_notifications=False
        )
        
        config_dict = config.to_dict()
        
        self.assertIsInstance(config_dict, dict)
        self.assertEqual(config_dict['schedule_type'], "weekly")
        self.assertEqual(config_dict['time'], "09:00")
        self.assertEqual(config_dict['days'], ["monday", "friday"])
        self.assertIsInstance(config_dict['batch_config'], dict)
        self.assertFalse(config_dict['email_notifications'])
    
    def test_schedule_config_from_dict(self):
        """Testet ScheduleConfig aus Dictionary-Erstellung"""
        config_dict = {
            'schedule_type': 'custom',
            'time': '12:00',
            'days': [],
            'interval_hours': 6,
            'batch_config': {
                'api_token': 'test_token',
                'hashtags': ['#test'],
                'min_score_threshold': 2.0
            },
            'email_notifications': True,
            'email_recipients': ['test@example.com'],
            'smtp_server': 'smtp.gmail.com',
            'smtp_port': 587,
            'smtp_username': 'test@gmail.com',
            'smtp_password': 'password123',
            'auto_cleanup': True,
            'cleanup_days': 30
        }
        
        config = ScheduleConfig.from_dict(config_dict)
        
        self.assertEqual(config.schedule_type, "custom")
        self.assertEqual(config.time, "12:00")
        self.assertEqual(config.interval_hours, 6)
        self.assertIsNotNone(config.batch_config)
        self.assertTrue(config.email_notifications)
        self.assertEqual(config.email_recipients, ["test@example.com"])
    
    def test_schedule_config_defaults(self):
        """Testet ScheduleConfig-Standardwerte"""
        config = ScheduleConfig(
            schedule_type="daily",
            time="10:00"
        )
        
        self.assertEqual(config.days, None)
        self.assertEqual(config.interval_hours, 24)
        self.assertEqual(config.batch_config, None)
        self.assertFalse(config.email_notifications)
        self.assertEqual(config.email_recipients, None)
        self.assertEqual(config.smtp_server, "smtp.gmail.com")
        self.assertEqual(config.smtp_port, 587)
        self.assertEqual(config.smtp_username, "")
        self.assertEqual(config.smtp_password, "")
        self.assertTrue(config.auto_cleanup)
        self.assertEqual(config.cleanup_days, 30)


class TestScheduler(unittest.TestCase):
    """Test-Klasse für Scheduler"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Verzeichnisse und Dateien
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db_path = os.path.join(self.temp_dir, "test_scheduler.db")
        
        # Erstelle Test-Datenbank
        self._create_test_database()
        
        # Initialisiere Scheduler
        self.scheduler = Scheduler(db_path=self.temp_db_path)
    
    def tearDown(self):
        """Cleanup nach jedem Test"""
        # Stoppe Scheduler falls läuft
        if self.scheduler.is_running:
            self.scheduler.stop()
        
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
            
            CREATE TABLE IF NOT EXISTS scheduler_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                schedule_id TEXT,
                status TEXT,
                message TEXT,
                created_at TEXT
            );
        """)
        
        # Füge Test-Videos hinzu
        test_videos = [
            ("test1", "https://tiktok.com/@user1/video/123", "2024-01-01T10:00:00Z", 
             1000, 5000, "user1", 100, 20, 10, "2024-01-01T12:00:00Z", 2.5),
            ("test2", "https://tiktok.com/@user2/video/456", "2024-01-01T11:00:00Z", 
             5000, 10000, "user2", 500, 100, 50, "2024-01-01T12:00:00Z", 3.2),
        ]
        
        cursor.executemany("""
            INSERT INTO videos (video_id, url, create_time, views, followers, 
                               account_handle, likes, comments, shares, pulled_at, score_z_star)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, test_videos)
        
        conn.commit()
        conn.close()
    
    def test_scheduler_initialization(self):
        """Testet Scheduler-Initialisierung"""
        self.assertIsNotNone(self.scheduler)
        self.assertEqual(self.scheduler.db_path, self.temp_db_path)
        self.assertFalse(self.scheduler.is_running)
        self.assertIsNone(self.scheduler.scheduler_thread)
        self.assertEqual(len(self.scheduler.scheduled_jobs), 0)
        self.assertIsNotNone(self.scheduler.batch_processor)
        self.assertIsNone(self.scheduler.progress_callback)
    
    def test_set_progress_callback(self):
        """Testet Progress-Callback-Setzung"""
        def test_callback(message):
            pass
        
        self.scheduler.set_progress_callback(test_callback)
        self.assertEqual(self.scheduler.progress_callback, test_callback)
    
    @patch('scheduler.schedule')
    def test_schedule_daily_job(self, mock_schedule):
        """Testet tägliche Job-Planung"""
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0
        )
        
        config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            batch_config=batch_config
        )
        
        # Teste Job-Planung
        job_id = self.scheduler.schedule_job("test_job", config)
        
        # Prüfe ob Job erstellt wurde
        self.assertIsNotNone(job_id)
        self.assertIn(job_id, self.scheduler.scheduled_jobs)
        
        # Prüfe ob Schedule aufgerufen wurde
        mock_schedule.every().day.at.assert_called_once_with("14:30")
    
    @patch('scheduler.schedule')
    def test_schedule_weekly_job(self, mock_schedule):
        """Testet wöchentliche Job-Planung"""
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(api_token="test_token")
        
        config = ScheduleConfig(
            schedule_type="weekly",
            time="09:00",
            days=["monday", "wednesday", "friday"],
            batch_config=batch_config
        )
        
        # Teste Job-Planung
        job_id = self.scheduler.schedule_job("test_weekly_job", config)
        
        # Prüfe ob Job erstellt wurde
        self.assertIsNotNone(job_id)
        self.assertIn(job_id, self.scheduler.scheduled_jobs)
        
        # Prüfe ob Schedule aufgerufen wurde
        mock_schedule.every.assert_called()
    
    @patch('scheduler.schedule')
    def test_schedule_custom_job(self, mock_schedule):
        """Testet benutzerdefinierte Job-Planung"""
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(api_token="test_token")
        
        config = ScheduleConfig(
            schedule_type="custom",
            time="12:00",
            interval_hours=6,
            batch_config=batch_config
        )
        
        # Teste Job-Planung
        job_id = self.scheduler.schedule_job("test_custom_job", config)
        
        # Prüfe ob Job erstellt wurde
        self.assertIsNotNone(job_id)
        self.assertIn(job_id, self.scheduler.scheduled_jobs)
        
        # Prüfe ob Schedule aufgerufen wurde
        mock_schedule.every.assert_called()
    
    def test_unschedule_job(self):
        """Testet Job-Aufhebung"""
        # Füge Test-Job hinzu
        self.scheduler.scheduled_jobs["test_job"] = Mock()
        
        # Teste Job-Aufhebung
        result = self.scheduler.unschedule_job("test_job")
        
        # Prüfe ob Job entfernt wurde
        self.assertTrue(result)
        self.assertNotIn("test_job", self.scheduler.scheduled_jobs)
        
        # Teste Aufhebung nicht existierender Jobs
        result = self.scheduler.unschedule_job("non_existent_job")
        self.assertFalse(result)
    
    def test_get_scheduled_jobs(self):
        """Testet Abruf geplanter Jobs"""
        # Füge Test-Jobs hinzu
        self.scheduler.scheduled_jobs["job1"] = Mock()
        self.scheduler.scheduled_jobs["job2"] = Mock()
        
        jobs = self.scheduler.get_scheduled_jobs()
        
        # Prüfe Jobs
        self.assertIsInstance(jobs, list)
        self.assertEqual(len(jobs), 2)
        self.assertIn("job1", jobs)
        self.assertIn("job2", jobs)
    
    @patch('scheduler.BatchProcessor')
    def test_run_scheduled_job(self, mock_batch_processor):
        """Testet Ausführung geplanter Jobs"""
        # Mock BatchProcessor
        mock_processor_instance = Mock()
        mock_processor_instance.process_batch.return_value = {
            'successful_downloads': 3,
            'failed_downloads': 1,
            'total_processed': 4,
            'processing_time': 30.5
        }
        mock_batch_processor.return_value = mock_processor_instance
        
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(
            api_token="test_token",
            hashtags=["#test"],
            min_score_threshold=2.0
        )
        
        config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            batch_config=batch_config
        )
        
        # Teste Job-Ausführung
        result = self.scheduler.run_scheduled_job("test_job", config)
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        self.assertIn('message', result)
        self.assertIn('processing_time', result)
        
        # Prüfe ob BatchProcessor aufgerufen wurde
        mock_processor_instance.process_batch.assert_called_once_with(batch_config)
    
    def test_log_scheduler_event(self):
        """Testet Scheduler-Event-Logging"""
        # Teste Event-Logging
        self.scheduler.log_scheduler_event(
            schedule_id="test_job",
            status="success",
            message="Job completed successfully"
        )
        
        # Prüfe ob Event in Datenbank gespeichert wurde
        conn = sqlite3.connect(self.temp_db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM scheduler_logs WHERE schedule_id = ?", ("test_job",))
        logs = cursor.fetchall()
        conn.close()
        
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0][1], "test_job")  # schedule_id
        self.assertEqual(logs[0][2], "success")   # status
        self.assertEqual(logs[0][3], "Job completed successfully")  # message
    
    def test_get_scheduler_logs(self):
        """Testet Abruf Scheduler-Logs"""
        # Füge Test-Logs hinzu
        self.scheduler.log_scheduler_event("job1", "success", "Job 1 completed")
        self.scheduler.log_scheduler_event("job2", "failed", "Job 2 failed")
        self.scheduler.log_scheduler_event("job1", "success", "Job 1 completed again")
        
        # Teste Log-Abruf
        logs = self.scheduler.get_scheduler_logs(limit=10)
        
        # Prüfe Logs
        self.assertIsInstance(logs, list)
        self.assertGreaterEqual(len(logs), 3)
        
        # Prüfe Log-Struktur
        if logs:
            log = logs[0]
            self.assertIn('id', log)
            self.assertIn('schedule_id', log)
            self.assertIn('status', log)
            self.assertIn('message', log)
            self.assertIn('created_at', log)
    
    def test_get_scheduler_statistics(self):
        """Testet Scheduler-Statistiken"""
        # Simuliere einige Job-Ausführungen
        self.scheduler.scheduler_stats['total_scheduled_runs'] = 10
        self.scheduler.scheduler_stats['successful_runs'] = 8
        self.scheduler.scheduler_stats['failed_runs'] = 2
        self.scheduler.scheduler_stats['last_run'] = datetime.now().isoformat()
        self.scheduler.scheduler_stats['next_run'] = (datetime.now() + timedelta(hours=1)).isoformat()
        
        stats = self.scheduler.get_scheduler_statistics()
        
        # Prüfe Statistiken
        self.assertIsInstance(stats, dict)
        self.assertEqual(stats['total_scheduled_runs'], 10)
        self.assertEqual(stats['successful_runs'], 8)
        self.assertEqual(stats['failed_runs'], 2)
        self.assertEqual(stats['success_rate'], 0.8)
        self.assertIn('last_run', stats)
        self.assertIn('next_run', stats)
    
    @patch('scheduler.smtplib.SMTP')
    def test_send_email_notification(self, mock_smtp):
        """Testet E-Mail-Benachrichtigungen"""
        # Mock SMTP
        mock_smtp_instance = Mock()
        mock_smtp.return_value = mock_smtp_instance
        
        config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            email_notifications=True,
            email_recipients=["test@example.com"],
            smtp_server="smtp.gmail.com",
            smtp_port=587,
            smtp_username="test@gmail.com",
            smtp_password="password123"
        )
        
        # Teste E-Mail-Versand
        result = self.scheduler.send_email_notification(
            config,
            "Test Job",
            "success",
            "Job completed successfully"
        )
        
        # Prüfe ob SMTP aufgerufen wurde
        mock_smtp_instance.starttls.assert_called_once()
        mock_smtp_instance.login.assert_called_once_with("test@gmail.com", "password123")
        mock_smtp_instance.send_message.assert_called_once()
    
    def test_validate_schedule_config(self):
        """Testet Schedule-Konfigurations-Validierung"""
        # Gültige Konfiguration
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(api_token="test_token")
        
        valid_config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            batch_config=batch_config
        )
        
        # Sollte keine Exception werfen
        try:
            self.scheduler.validate_schedule_config(valid_config)
        except Exception as e:
            self.fail(f"Gültige Konfiguration sollte keine Exception werfen: {e}")
        
        # Ungültige Konfigurationen
        invalid_configs = [
            ScheduleConfig(schedule_type="invalid", time="14:30"),  # Ungültiger Typ
            ScheduleConfig(schedule_type="daily", time="25:00"),    # Ungültige Zeit
            ScheduleConfig(schedule_type="weekly", time="14:30", days=["invalid_day"]),  # Ungültiger Tag
        ]
        
        for config in invalid_configs:
            with self.assertRaises(ValueError):
                self.scheduler.validate_schedule_config(config)
    
    def test_error_handling(self):
        """Testet Fehlerbehandlung"""
        # Teste mit ungültiger Datenbank
        invalid_scheduler = Scheduler(db_path="/invalid/path/database.db")
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            logs = invalid_scheduler.get_scheduler_logs()
            self.assertIsInstance(logs, list)
        except Exception as e:
            self.fail(f"get_scheduler_logs sollte keine Exception werfen: {e}")
    
    def test_performance_monitoring(self):
        """Testet Performance-Monitoring"""
        # Teste Performance-Tracking
        start_time = time.time()
        
        # Simuliere Job-Ausführung
        from batch_processor import BatchConfig
        
        batch_config = BatchConfig(api_token="test_token")
        
        config = ScheduleConfig(
            schedule_type="daily",
            time="14:30",
            batch_config=batch_config
        )
        
        # Mock BatchProcessor für Performance-Test
        with patch('scheduler.BatchProcessor') as mock_batch_processor:
            mock_processor_instance = Mock()
            mock_processor_instance.process_batch.return_value = {
                'successful_downloads': 2,
                'failed_downloads': 0,
                'total_processed': 2,
                'processing_time': 15.5
            }
            mock_batch_processor.return_value = mock_processor_instance
            
            result = self.scheduler.run_scheduled_job("test_job", config)
        
        end_time = time.time()
        
        # Prüfe Performance-Metriken
        self.assertIn('processing_time', result)
        self.assertGreater(result['processing_time'], 0)
        self.assertLess(result['processing_time'], end_time - start_time + 1)  # Toleranz


if __name__ == '__main__':
    unittest.main()
