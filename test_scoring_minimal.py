#!/usr/bin/env python3
"""
Tests für das scoring_minimal.py Modul
Testet alle Scoring-Funktionen und Datenbankoperationen
"""

import unittest
import sqlite3
import tempfile
import os
import datetime
from unittest.mock import patch, MagicMock
import sys
import os

# Füge src zum Python-Pfad hinzu
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from scoring_minimal import (
    ensure_db, parse_iso, hours_since, age_bucket, percentile_breaks,
    follower_decile, score_item, get_reference_stats, calculate_score
)

class TestScoringMinimal(unittest.TestCase):
    """Test-Klasse für das scoring_minimal Modul"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Datenbank für Tests
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix='.db')
        self.db_conn = ensure_db(self.temp_db_path)
        
        # Test-Daten einfügen
        self._insert_test_data()
    
    def tearDown(self):
        """Cleanup nach jedem Test"""
        self.db_conn.close()
        os.close(self.temp_db_fd)
        os.unlink(self.temp_db_path)
    
    def _insert_test_data(self):
        """Fügt Test-Daten in die Datenbank ein"""
        cursor = self.db_conn.cursor()
        
        # Test-Videos mit verschiedenen Eigenschaften
        test_videos = [
            # (video_id, url, create_time, views, followers, account_handle, likes, comments, shares, pulled_at)
            ("test1", "https://tiktok.com/@user1/video/123", "2024-01-01T10:00:00Z", 1000, 5000, "user1", 100, 20, 10, "2024-01-01T12:00:00Z"),
            ("test2", "https://tiktok.com/@user2/video/456", "2024-01-01T11:00:00Z", 5000, 10000, "user2", 500, 100, 50, "2024-01-01T12:00:00Z"),
            ("test3", "https://tiktok.com/@user3/video/789", "2024-01-01T09:00:00Z", 10000, 50000, "user3", 1000, 200, 100, "2024-01-01T12:00:00Z"),
            ("test4", "https://tiktok.com/@user4/video/101", "2024-01-01T08:00:00Z", 500, 1000, "user4", 50, 10, 5, "2024-01-01T12:00:00Z"),
            ("test5", "https://tiktok.com/@user5/video/202", "2024-01-01T07:00:00Z", 20000, 100000, "user5", 2000, 400, 200, "2024-01-01T12:00:00Z"),
        ]
        
        cursor.executemany("""
            INSERT INTO videos_min (video_id, url, create_time, views, followers, 
                                   account_handle, likes, comments, shares, pulled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, test_videos)
        
        self.db_conn.commit()
    
    def test_ensure_db(self):
        """Testet die Datenbank-Initialisierung"""
        # Teste mit neuer Datenbank
        temp_fd, temp_path = tempfile.mkstemp(suffix='.db')
        try:
            conn = ensure_db(temp_path)
            
            # Prüfe ob Tabellen existieren
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            self.assertIn('videos_min', tables)
            self.assertIn('ref_scores_30d', tables)
            
            # Prüfe Indizes
            cursor.execute("SELECT name FROM sqlite_master WHERE type='index'")
            indexes = [row[0] for row in cursor.fetchall()]
            
            self.assertIn('idx_videos_min_ct', indexes)
            self.assertIn('idx_videos_min_acc', indexes)
            
            conn.close()
        finally:
            os.close(temp_fd)
            os.unlink(temp_path)
    
    def test_parse_iso(self):
        """Testet ISO-Datums-Parsing"""
        # Teste gültige ISO-Strings
        dt1 = parse_iso("2024-01-01T10:00:00Z")
        self.assertIsNotNone(dt1)
        self.assertEqual(dt1.year, 2024)
        self.assertEqual(dt1.month, 1)
        self.assertEqual(dt1.day, 1)
        self.assertEqual(dt1.hour, 10)
        
        # Teste ohne Z-Suffix
        dt2 = parse_iso("2024-01-01T10:00:00")
        self.assertIsNotNone(dt2)
        
        # Teste ungültige Strings
        dt3 = parse_iso("invalid-date")
        self.assertIsNone(dt3)
        
        dt4 = parse_iso("")
        self.assertIsNone(dt4)
    
    def test_hours_since(self):
        """Testet Stunden-Berechnung"""
        # Teste mit verschiedenen Zeitdifferenzen
        now = datetime.datetime.now(datetime.timezone.utc)
        
        # 1 Stunde zurück
        one_hour_ago = now - datetime.timedelta(hours=1)
        hours = hours_since(one_hour_ago)
        self.assertAlmostEqual(hours, 1.0, delta=0.1)
        
        # 30 Minuten zurück
        thirty_min_ago = now - datetime.timedelta(minutes=30)
        hours = hours_since(thirty_min_ago)
        self.assertAlmostEqual(hours, 0.5, delta=0.1)
        
        # Zukunft (sollte 0.001 zurückgeben)
        future = now + datetime.timedelta(hours=1)
        hours = hours_since(future)
        self.assertAlmostEqual(hours, 0.001, delta=0.001)
    
    def test_age_bucket(self):
        """Testet Alters-Bucket-Kategorisierung"""
        # Teste verschiedene Alters-Grenzen
        self.assertEqual(age_bucket(0.3), "<= 0.5h")
        self.assertEqual(age_bucket(0.7), "<= 1h")
        self.assertEqual(age_bucket(2.5), "<= 3h")
        self.assertEqual(age_bucket(5.0), "<= 6h")
        self.assertEqual(age_bucket(20.0), "<= 24h")
        self.assertEqual(age_bucket(50.0), "<= 72h")
        self.assertEqual(age_bucket(100.0), "> 72h")
    
    def test_percentile_breaks(self):
        """Testet Percentile-Berechnung"""
        # Teste mit verschiedenen Datensätzen
        values = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        deciles = [0.1, 0.5, 0.9]
        
        breaks = percentile_breaks(values, deciles)
        self.assertEqual(len(breaks), 3)
        self.assertEqual(breaks[0], 1)  # 10. Percentile
        self.assertEqual(breaks[1], 5)  # 50. Percentile (Median)
        self.assertEqual(breaks[2], 10)  # 90. Percentile
        
        # Teste mit leerer Liste
        breaks_empty = percentile_breaks([], deciles)
        self.assertEqual(breaks_empty, [0, 0, 0])
        
        # Teste mit einem Element
        breaks_single = percentile_breaks([42], deciles)
        self.assertEqual(breaks_single, [42, 42, 42])
    
    def test_follower_decile(self):
        """Testet Follower-Decile-Berechnung"""
        # Teste mit verschiedenen Follower-Zahlen
        decile1 = follower_decile(self.db_conn, 500)
        decile2 = follower_decile(self.db_conn, 5000)
        decile3 = follower_decile(self.db_conn, 50000)
        decile4 = follower_decile(self.db_conn, 100000)
        
        # Prüfe ob Deciles im gültigen Bereich sind
        self.assertGreaterEqual(decile1, 1)
        self.assertLessEqual(decile1, 10)
        self.assertGreaterEqual(decile2, 1)
        self.assertLessEqual(decile2, 10)
        self.assertGreaterEqual(decile3, 1)
        self.assertLessEqual(decile3, 10)
        self.assertGreaterEqual(decile4, 1)
        self.assertLessEqual(decile4, 10)
        
        # Teste mit None
        decile_none = follower_decile(self.db_conn, None)
        self.assertEqual(decile_none, 5)  # Standard-Fallback
    
    def test_get_reference_stats(self):
        """Testet Referenz-Statistiken-Berechnung"""
        # Teste mit verschiedenen Parametern
        stats1 = get_reference_stats(self.db_conn, "age=<= 1h", "fdec=5")
        stats2 = get_reference_stats(self.db_conn, "age=<= 3h", "fdec=7")
        
        # Prüfe ob Statistiken berechnet wurden
        self.assertIsNotNone(stats1)
        self.assertIsNotNone(stats2)
        
        # Prüfe Struktur der Statistiken
        if stats1:
            self.assertIn('median_score', stats1)
            self.assertIn('mad_score', stats1)
            self.assertIn('n', stats1)
        
        if stats2:
            self.assertIn('median_score', stats2)
            self.assertIn('mad_score', stats2)
            self.assertIn('n', stats2)
    
    def test_score_item(self):
        """Testet Video-Scoring"""
        # Teste Scoring mit verschiedenen Videos
        video_data1 = {
            'video_id': 'test1',
            'url': 'https://tiktok.com/@user1/video/123',
            'create_time': '2024-01-01T10:00:00Z',
            'views': 1000,
            'followers': 5000,
            'account_handle': 'user1',
            'likes': 100,
            'comments': 20,
            'shares': 10,
            'pulled_at': '2024-01-01T12:00:00Z'
        }
        
        score1 = score_item(self.db_conn, video_data1)
        
        # Prüfe ob Score berechnet wurde
        self.assertIsNotNone(score1)
        self.assertIsInstance(score1, dict)
        
        # Prüfe Score-Komponenten
        self.assertIn('score_z_anr', score1)
        self.assertIn('score_z_cbr', score1)
        self.assertIn('score_z_star', score1)
        self.assertIn('components', score1)
        
        # Teste mit Video ohne Views
        video_data2 = {
            'video_id': 'test_no_views',
            'url': 'https://tiktok.com/@user2/video/456',
            'create_time': '2024-01-01T10:00:00Z',
            'views': 0,
            'followers': 1000,
            'account_handle': 'user2',
            'likes': 0,
            'comments': 0,
            'shares': 0,
            'pulled_at': '2024-01-01T12:00:00Z'
        }
        
        score2 = score_item(self.db_conn, video_data2)
        self.assertIsNotNone(score2)
    
    def test_calculate_score(self):
        """Testet Score-Berechnung mit verschiedenen Gewichtungen"""
        # Teste mit Standard-Gewichtungen
        components = {
            'anr': {'value': 1.5, 'weight': 0.5},
            'cbr': {'value': 0.8, 'weight': 0.3},
            'engagement': {'value': 1.2, 'weight': 0.2}
        }
        
        score = calculate_score(components)
        self.assertIsInstance(score, float)
        self.assertGreater(score, 0)
        
        # Teste mit angepassten Gewichtungen
        custom_weights = {
            'anr': {'value': 2.0, 'weight': 0.7},
            'cbr': {'value': 1.0, 'weight': 0.2},
            'engagement': {'value': 0.5, 'weight': 0.1}
        }
        
        custom_score = calculate_score(custom_weights)
        self.assertIsInstance(custom_score, float)
        self.assertGreater(custom_score, 0)
        
        # Teste mit leeren Komponenten
        empty_score = calculate_score({})
        self.assertEqual(empty_score, 0.0)
    
    def test_database_operations(self):
        """Testet Datenbank-Operationen"""
        cursor = self.db_conn.cursor()
        
        # Teste Video-Einfügung
        test_video = {
            'video_id': 'test_insert',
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
        
        cursor.execute("""
            INSERT INTO videos_min (video_id, url, create_time, views, followers, 
                                   account_handle, likes, comments, shares, pulled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            test_video['video_id'], test_video['url'], test_video['create_time'],
            test_video['views'], test_video['followers'], test_video['account_handle'],
            test_video['likes'], test_video['comments'], test_video['shares'],
            test_video['pulled_at']
        ))
        
        self.db_conn.commit()
        
        # Prüfe ob Video eingefügt wurde
        cursor.execute("SELECT COUNT(*) FROM videos_min WHERE video_id = ?", ('test_insert',))
        count = cursor.fetchone()[0]
        self.assertEqual(count, 1)
        
        # Teste Video-Abfrage
        cursor.execute("SELECT * FROM videos_min WHERE video_id = ?", ('test_insert',))
        row = cursor.fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row[0], 'test_insert')  # video_id
    
    def test_error_handling(self):
        """Testet Fehlerbehandlung"""
        # Teste mit ungültigen Daten
        invalid_video = {
            'video_id': 'invalid',
            'url': 'invalid-url',
            'create_time': 'invalid-date',
            'views': -1,  # Ungültige Views
            'followers': None,
            'account_handle': '',
            'likes': None,
            'comments': None,
            'shares': None,
            'pulled_at': 'invalid-date'
        }
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            score = score_item(self.db_conn, invalid_video)
            self.assertIsNotNone(score)
        except Exception as e:
            self.fail(f"score_item sollte keine Exception werfen: {e}")
    
    def test_performance_with_large_dataset(self):
        """Testet Performance mit größerem Datensatz"""
        cursor = self.db_conn.cursor()
        
        # Füge 100 weitere Test-Videos hinzu
        for i in range(100):
            video_data = (
                f"perf_test_{i}",
                f"https://tiktok.com/@user{i}/video/{i}",
                "2024-01-01T10:00:00Z",
                1000 + i * 100,
                5000 + i * 500,
                f"user{i}",
                100 + i * 10,
                20 + i * 2,
                10 + i,
                "2024-01-01T12:00:00Z"
            )
            
            cursor.execute("""
                INSERT INTO videos_min (video_id, url, create_time, views, followers, 
                                       account_handle, likes, comments, shares, pulled_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, video_data)
        
        self.db_conn.commit()
        
        # Teste Scoring mit neuem Video
        test_video = {
            'video_id': 'performance_test',
            'url': 'https://tiktok.com/@test/video/999',
            'create_time': '2024-01-01T10:00:00Z',
            'views': 10000,
            'followers': 25000,
            'account_handle': 'testuser',
            'likes': 800,
            'comments': 150,
            'shares': 80,
            'pulled_at': '2024-01-01T12:00:00Z'
        }
        
        # Sollte in akzeptabler Zeit ausgeführt werden
        import time
        start_time = time.time()
        score = score_item(self.db_conn, test_video)
        end_time = time.time()
        
        self.assertIsNotNone(score)
        self.assertLess(end_time - start_time, 5.0)  # Sollte unter 5 Sekunden sein


if __name__ == '__main__':
    unittest.main()
