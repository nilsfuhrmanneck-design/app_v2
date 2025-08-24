#!/usr/bin/env python3
"""
Scheduler für TikTok Scraper
Automatische, zeitgesteuerte Scraping-Sessions
"""

import sqlite3
import json
import logging
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from pathlib import Path
import schedule
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Import der bestehenden Module
from batch_processor import BatchProcessor, BatchConfig

# Logging konfigurieren
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ScheduleConfig:
    """Konfiguration für geplante Sessions"""
    # Zeitplan-Konfiguration
    schedule_type: str  # 'daily', 'weekly', 'custom'
    time: str  # 'HH:MM' Format
    days: List[str] = None  # ['monday', 'tuesday', ...] für weekly
    interval_hours: int = 24  # für custom intervals
    
    # Batch-Konfiguration
    batch_config: BatchConfig = None
    
    # Benachrichtigungen
    email_notifications: bool = False
    email_recipients: List[str] = None
    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    
    # Automatische Bereinigung
    auto_cleanup: bool = True
    cleanup_days: int = 30  # Lösche Daten älter als X Tage
    
    def to_dict(self) -> Dict:
        return {
            'schedule_type': self.schedule_type,
            'time': self.time,
            'days': self.days or [],
            'interval_hours': self.interval_hours,
            'batch_config': self.batch_config.to_dict() if self.batch_config else None,
            'email_notifications': self.email_notifications,
            'email_recipients': self.email_recipients or [],
            'smtp_server': self.smtp_server,
            'smtp_port': self.smtp_port,
            'smtp_username': self.smtp_username,
            'smtp_password': self.smtp_password,
            'auto_cleanup': self.auto_cleanup,
            'cleanup_days': self.cleanup_days
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'ScheduleConfig':
        batch_config_data = data.get('batch_config')
        if batch_config_data:
            data['batch_config'] = BatchConfig.from_dict(batch_config_data)
        return cls(**data)

class Scheduler:
    """Scheduler für automatische Scraping-Sessions"""
    
    def __init__(self, db_path: str = "tiktok_scraper.db"):
        self.db_path = db_path
        self.is_running = False
        self.scheduler_thread = None
        self.scheduled_jobs = {}
        self.batch_processor = BatchProcessor(db_path=db_path)
        self.progress_callback = None
        
        # Scheduler-Statistiken
        self.scheduler_stats = {
            'total_scheduled_runs': 0,
            'successful_runs': 0,
            'failed_runs': 0,
            'last_run': None,
            'next_run': None
        }
    
    def set_progress_callback(self, callback: Callable):
        """Setzt Callback für Fortschritts-Updates"""
        self.progress_callback = callback
        self.batch_processor.set_progress_callback(callback)
    
    def _update_progress(self, stage: str, progress: float, message: str):
        """Sendet Fortschritts-Update"""
        if self.progress_callback:
            self.progress_callback(stage, progress, message)
    
    def add_scheduled_job(self, job_id: str, config: ScheduleConfig) -> bool:
        """Fügt einen geplanten Job hinzu"""
        try:
            # Speichere Konfiguration in Datenbank
            self._save_schedule_config(job_id, config)
            
            # Erstelle Schedule basierend auf Typ
            if config.schedule_type == 'daily':
                schedule.every().day.at(config.time).do(
                    self._run_scheduled_batch, job_id, config
                ).tag(job_id)
                
            elif config.schedule_type == 'weekly':
                for day in config.days:
                    getattr(schedule.every(), day.lower()).at(config.time).do(
                        self._run_scheduled_batch, job_id, config
                    ).tag(job_id)
                    
            elif config.schedule_type == 'custom':
                schedule.every(config.interval_hours).hours.do(
                    self._run_scheduled_batch, job_id, config
                ).tag(job_id)
            
            self.scheduled_jobs[job_id] = config
            logger.info(f"Geplanter Job hinzugefügt: {job_id} ({config.schedule_type})")
            
            # Aktualisiere nächsten Lauf
            self._update_next_run()
            
            return True
            
        except Exception as e:
            logger.error(f"Fehler beim Hinzufügen des geplanten Jobs: {e}")
            return False
    
    def remove_scheduled_job(self, job_id: str) -> bool:
        """Entfernt einen geplanten Job"""
        try:
            # Entferne aus Schedule
            schedule.clear(job_id)
            
            # Entferne aus lokaler Liste
            if job_id in self.scheduled_jobs:
                del self.scheduled_jobs[job_id]
            
            # Lösche aus Datenbank
            self._delete_schedule_config(job_id)
            
            logger.info(f"Geplanter Job entfernt: {job_id}")
            return True
            
        except Exception as e:
            logger.error(f"Fehler beim Entfernen des geplanten Jobs: {e}")
            return False
    
    def _run_scheduled_batch(self, job_id: str, config: ScheduleConfig):
        """Führt einen geplanten Batch aus"""
        try:
            logger.info(f"Starte geplanten Batch: {job_id}")
            self._update_progress("scheduler", 0.0, f"Starte geplanten Batch: {job_id}")
            
            # Aktualisiere Statistiken
            self.scheduler_stats['total_scheduled_runs'] += 1
            self.scheduler_stats['last_run'] = datetime.now().isoformat()
            
            # Führe Batch aus
            if config.batch_config:
                result = self.batch_processor.run_complete_batch(config.batch_config)
                
                # Aktualisiere Statistiken
                if result['success']:
                    self.scheduler_stats['successful_runs'] += 1
                else:
                    self.scheduler_stats['failed_runs'] += 1
                
                # Sende Benachrichtigung
                if config.email_notifications:
                    self._send_email_notification(job_id, config, result)
                
                # Automatische Bereinigung
                if config.auto_cleanup:
                    self._cleanup_old_data(config.cleanup_days)
                
                self._update_progress("scheduler", 100.0, f"Geplanter Batch abgeschlossen: {job_id}")
                logger.info(f"Geplanter Batch abgeschlossen: {job_id}")
                
            else:
                logger.error(f"Keine Batch-Konfiguration für Job: {job_id}")
                
        except Exception as e:
            logger.error(f"Fehler beim Ausführen des geplanten Batches {job_id}: {e}")
            self.scheduler_stats['failed_runs'] += 1
    
    def _send_email_notification(self, job_id: str, config: ScheduleConfig, result: Dict):
        """Sendet E-Mail-Benachrichtigung"""
        try:
            if not config.email_recipients or not config.smtp_username:
                return
            
            # Erstelle E-Mail-Inhalt
            subject = f"TikTok Scraper - Geplanter Batch {job_id}"
            
            body = f"""
            <h2>TikTok Scraper Batch-Report</h2>
            <p><strong>Job ID:</strong> {job_id}</p>
            <p><strong>Zeitpunkt:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p><strong>Status:</strong> {'✅ Erfolgreich' if result['success'] else '❌ Fehlgeschlagen'}</p>
            
            <h3>Ergebnisse:</h3>
            <ul>
                <li>Scraping: {result.get('batch_details', {}).get('results', {}).get('scraping', {}).get('scraped_videos', 0)} Videos</li>
                <li>Scoring: {result.get('batch_details', {}).get('results', {}).get('scoring', {}).get('scored_videos', 0)} Videos</li>
                <li>Downloads: {result.get('batch_details', {}).get('results', {}).get('download', {}).get('downloaded_count', 0)} Videos</li>
            </ul>
            
            <p><strong>Nachricht:</strong> {result.get('message', 'Keine Nachricht')}</p>
            
            <h3>Statistiken:</h3>
            <ul>
                <li>Gesamt Batches: {self.scheduler_stats['total_scheduled_runs']}</li>
                <li>Erfolgreich: {self.scheduler_stats['successful_runs']}</li>
                <li>Fehlgeschlagen: {self.scheduler_stats['failed_runs']}</li>
            </ul>
            """
            
            # Erstelle E-Mail
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = config.smtp_username
            msg['To'] = ', '.join(config.email_recipients)
            
            html_part = MIMEText(body, 'html')
            msg.attach(html_part)
            
            # Sende E-Mail
            with smtplib.SMTP(config.smtp_server, config.smtp_port) as server:
                server.starttls()
                server.login(config.smtp_username, config.smtp_password)
                server.send_message(msg)
            
            logger.info(f"E-Mail-Benachrichtigung gesendet für Job: {job_id}")
            
        except Exception as e:
            logger.error(f"Fehler beim Senden der E-Mail-Benachrichtigung: {e}")
    
    def _cleanup_old_data(self, days: int):
        """Bereinigt alte Daten"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days)
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Lösche alte Videos
            cursor.execute("""
                DELETE FROM videos 
                WHERE create_time < ?
            """, (cutoff_date.isoformat(),))
            
            deleted_videos = cursor.rowcount
            
            # Lösche alte Batch-Reports
            cursor.execute("""
                DELETE FROM batch_reports 
                WHERE timestamp < ?
            """, (cutoff_date.isoformat(),))
            
            deleted_reports = cursor.rowcount
            
            conn.commit()
            conn.close()
            
            logger.info(f"Bereinigung abgeschlossen: {deleted_videos} Videos, {deleted_reports} Reports gelöscht")
            
        except Exception as e:
            logger.error(f"Fehler bei der Datenbereinigung: {e}")
    
    def start_scheduler(self):
        """Startet den Scheduler"""
        if self.is_running:
            logger.warning("Scheduler läuft bereits")
            return False
        
        self.is_running = True
        
        # Lade gespeicherte Jobs
        self._load_saved_jobs()
        
        # Starte Scheduler-Thread
        self.scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self.scheduler_thread.start()
        
        logger.info("Scheduler gestartet")
        return True
    
    def stop_scheduler(self):
        """Stoppt den Scheduler"""
        if not self.is_running:
            return False
        
        self.is_running = False
        
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        
        logger.info("Scheduler gestoppt")
        return True
    
    def _scheduler_loop(self):
        """Hauptschleife des Schedulers"""
        while self.is_running:
            try:
                schedule.run_pending()
                time.sleep(60)  # Prüfe jede Minute
            except Exception as e:
                logger.error(f"Fehler in Scheduler-Loop: {e}")
                time.sleep(60)
    
    def _load_saved_jobs(self):
        """Lädt gespeicherte Jobs aus der Datenbank"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Erstelle Tabelle falls nicht vorhanden
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS scheduled_jobs (
                    job_id TEXT PRIMARY KEY,
                    config_data TEXT,
                    created_at TEXT
                )
            """)
            
            cursor.execute("SELECT job_id, config_data FROM scheduled_jobs")
            rows = cursor.fetchall()
            conn.close()
            
            for row in rows:
                job_id, config_data = row
                try:
                    config_dict = json.loads(config_data)
                    config = ScheduleConfig.from_dict(config_dict)
                    self.add_scheduled_job(job_id, config)
                except Exception as e:
                    logger.error(f"Fehler beim Laden des Jobs {job_id}: {e}")
            
            logger.info(f"{len(rows)} gespeicherte Jobs geladen")
            
        except Exception as e:
            logger.error(f"Fehler beim Laden der gespeicherten Jobs: {e}")
    
    def _save_schedule_config(self, job_id: str, config: ScheduleConfig):
        """Speichert Job-Konfiguration in der Datenbank"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT OR REPLACE INTO scheduled_jobs (job_id, config_data, created_at)
                VALUES (?, ?, ?)
            """, (
                job_id,
                json.dumps(config.to_dict()),
                datetime.now().isoformat()
            ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Fehler beim Speichern der Job-Konfiguration: {e}")
    
    def _delete_schedule_config(self, job_id: str):
        """Löscht Job-Konfiguration aus der Datenbank"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("DELETE FROM scheduled_jobs WHERE job_id = ?", (job_id,))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Fehler beim Löschen der Job-Konfiguration: {e}")
    
    def _update_next_run(self):
        """Aktualisiert die nächste geplante Ausführung"""
        try:
            next_run = schedule.next_run()
            if next_run:
                self.scheduler_stats['next_run'] = next_run.isoformat()
        except:
            self.scheduler_stats['next_run'] = None
    
    def get_scheduler_status(self) -> Dict:
        """Gibt Scheduler-Status zurück"""
        return {
            'is_running': self.is_running,
            'scheduled_jobs': len(self.scheduled_jobs),
            'stats': self.scheduler_stats,
            'jobs': [
                {
                    'job_id': job_id,
                    'config': config.to_dict()
                }
                for job_id, config in self.scheduled_jobs.items()
            ]
        }
    
    def run_job_now(self, job_id: str) -> bool:
        """Führt einen Job sofort aus"""
        if job_id not in self.scheduled_jobs:
            logger.error(f"Job nicht gefunden: {job_id}")
            return False
        
        config = self.scheduled_jobs[job_id]
        self._run_scheduled_batch(job_id, config)
        return True

# Beispiel-Nutzung
if __name__ == "__main__":
    # Beispiel-Batch-Konfiguration
    batch_config = BatchConfig(
        api_token="your_api_token_here",
        hashtags=["viral", "funny"],
        creators=["nba"],
        search_terms=["street workout"],
        raw_pool_size=50,
        target_downloads=10,
        min_score_threshold=2.5,
        max_videos_to_download=20
    )
    
    # Beispiel-Schedule-Konfiguration
    schedule_config = ScheduleConfig(
        schedule_type='daily',
        time='02:00',  # 2 Uhr morgens
        batch_config=batch_config,
        email_notifications=True,
        email_recipients=['user@example.com'],
        smtp_username='your_email@gmail.com',
        smtp_password='your_app_password',
        auto_cleanup=True,
        cleanup_days=30
    )
    
    # Initialisiere Scheduler
    scheduler = Scheduler()
    
    def progress_callback(stage, progress, message):
        print(f"[SCHEDULER] {stage}: {progress:.1f}% - {message}")
    
    scheduler.set_progress_callback(progress_callback)
    
    # Füge geplanten Job hinzu
    print("📅 Füge geplanten Job hinzu...")
    scheduler.add_scheduled_job("daily_scraping", schedule_config)
    
    # Starte Scheduler
    print("🚀 Starte Scheduler...")
    scheduler.start_scheduler()
    
    try:
        # Laufende Schleife
        while True:
            time.sleep(60)
            status = scheduler.get_scheduler_status()
            print(f"Status: {status['is_running']}, Jobs: {status['scheduled_jobs']}")
    except KeyboardInterrupt:
        print("\n⏹️ Stoppe Scheduler...")
        scheduler.stop_scheduler()
