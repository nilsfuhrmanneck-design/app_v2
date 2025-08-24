#!/usr/bin/env python3
"""
Tests für das analyze_metadata.py Modul
Testet Metadaten-Analyse und Score-Berechnung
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

from analyze_metadata import MetadataAnalyzer

class TestMetadataAnalyzer(unittest.TestCase):
    """Test-Klasse für MetadataAnalyzer"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Verzeichnisse und Dateien
        self.temp_dir = tempfile.mkdtemp()
        self.temp_downloads_dir = os.path.join(self.temp_dir, "downloads")
        self.temp_db_path = os.path.join(self.temp_dir, "test_metadata.db")
        
        # Erstelle Test-Verzeichnisse
        os.makedirs(self.temp_downloads_dir, exist_ok=True)
        os.makedirs(os.path.join(self.temp_downloads_dir, "metadata"), exist_ok=True)
        
        # Erstelle Test-Metadaten-Dateien
        self._create_test_metadata_files()
        
        # Initialisiere MetadataAnalyzer
        self.analyzer = MetadataAnalyzer(
            downloads_dir=self.temp_downloads_dir,
            db_path=self.temp_db_path
        )
    
    def tearDown(self):
        """Cleanup nach jedem Test"""
        # Cleanup temporäre Dateien
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def _create_test_metadata_files(self):
        """Erstellt Test-Metadaten-Dateien"""
        metadata_dir = os.path.join(self.temp_downloads_dir, "metadata")
        
        # Test-Metadaten
        test_metadata = [
            {
                "video_id": "test1",
                "author_username": "user1",
                "play_count": 1000,
                "digg_count": 100,
                "comment_count": 20,
                "share_count": 10,
                "raw_api_data": {
                    "author": {
                        "followerCount": 5000
                    },
                    "musicMeta": {
                        "playCount": 50000
                    }
                }
            },
            {
                "video_id": "test2",
                "author_username": "user2",
                "play_count": 5000,
                "digg_count": 500,
                "comment_count": 100,
                "share_count": 50,
                "raw_api_data": {
                    "author": {
                        "followerCount": 10000
                    },
                    "musicMeta": {
                        "playCount": 100000
                    }
                }
            },
            {
                "video_id": "test3",
                "author_username": "user3",
                "play_count": 10000,
                "digg_count": 1000,
                "comment_count": 200,
                "share_count": 100,
                "raw_api_data": {
                    "author": {
                        "followerCount": 50000
                    },
                    "musicMeta": {
                        "playCount": 200000
                    }
                }
            }
        ]
        
        # Erstelle Metadaten-Dateien
        for i, metadata in enumerate(test_metadata):
            filename = f"{metadata['video_id']}_metadata.json"
            filepath = os.path.join(metadata_dir, filename)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)
    
    def test_metadata_analyzer_initialization(self):
        """Testet MetadataAnalyzer-Initialisierung"""
        self.assertIsNotNone(self.analyzer)
        self.assertEqual(self.analyzer.downloads_dir, self.temp_downloads_dir)
        self.assertEqual(self.analyzer.db_path, self.temp_db_path)
        self.assertEqual(self.analyzer.metadata_dir, os.path.join(self.temp_downloads_dir, "metadata"))
        self.assertIsInstance(self.analyzer.weights, dict)
        self.assertIn('views_weight', self.analyzer.weights)
        self.assertIn('engagement_weight', self.analyzer.weights)
        self.assertIn('creator_weight', self.analyzer.weights)
        self.assertIn('audio_weight', self.analyzer.weights)
    
    def test_load_all_metadata(self):
        """Testet Laden aller Metadaten"""
        # Teste Metadaten-Laden
        all_metadata = self.analyzer.load_all_metadata()
        
        # Prüfe Ergebnisse
        self.assertIsInstance(all_metadata, list)
        self.assertEqual(len(all_metadata), 3)  # 3 Test-Dateien
        
        # Prüfe Metadaten-Struktur
        for metadata in all_metadata:
            self.assertIn('video_id', metadata)
            self.assertIn('author_username', metadata)
            self.assertIn('play_count', metadata)
            self.assertIn('digg_count', metadata)
            self.assertIn('comment_count', metadata)
            self.assertIn('share_count', metadata)
            self.assertIn('raw_api_data', metadata)
    
    def test_load_all_metadata_empty_directory(self):
        """Testet Metadaten-Laden mit leerem Verzeichnis"""
        # Erstelle Analyzer mit leerem Verzeichnis
        empty_dir = os.path.join(self.temp_dir, "empty_downloads")
        os.makedirs(empty_dir, exist_ok=True)
        os.makedirs(os.path.join(empty_dir, "metadata"), exist_ok=True)
        
        empty_analyzer = MetadataAnalyzer(downloads_dir=empty_dir)
        
        # Teste Metadaten-Laden
        all_metadata = empty_analyzer.load_all_metadata()
        
        # Prüfe Ergebnisse
        self.assertIsInstance(all_metadata, list)
        self.assertEqual(len(all_metadata), 0)
    
    def test_load_all_metadata_invalid_directory(self):
        """Testet Metadaten-Laden mit ungültigem Verzeichnis"""
        # Erstelle Analyzer mit ungültigem Verzeichnis
        invalid_analyzer = MetadataAnalyzer(downloads_dir="/invalid/path")
        
        # Teste Metadaten-Laden
        all_metadata = invalid_analyzer.load_all_metadata()
        
        # Prüfe Ergebnisse
        self.assertIsInstance(all_metadata, list)
        self.assertEqual(len(all_metadata), 0)
    
    def test_calculate_video_score(self):
        """Testet Video-Score-Berechnung"""
        # Teste Metadaten
        metadata = {
            "video_id": "test1",
            "author_username": "user1",
            "play_count": 1000,
            "digg_count": 100,
            "comment_count": 20,
            "share_count": 10,
            "raw_api_data": {
                "author": {
                    "followerCount": 5000
                },
                "musicMeta": {
                    "playCount": 50000
                }
            }
        }
        
        # Teste Score-Berechnung
        score = self.analyzer.calculate_video_score(metadata)
        
        # Prüfe Score
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 10)  # Maximaler Score sollte 10 sein
    
    def test_calculate_video_score_with_zero_views(self):
        """Testet Score-Berechnung mit 0 Views"""
        # Teste Metadaten mit 0 Views
        metadata = {
            "video_id": "test_zero",
            "author_username": "user1",
            "play_count": 0,
            "digg_count": 0,
            "comment_count": 0,
            "share_count": 0,
            "raw_api_data": {
                "author": {
                    "followerCount": 1000
                },
                "musicMeta": {
                    "playCount": 1000
                }
            }
        }
        
        # Teste Score-Berechnung
        score = self.analyzer.calculate_video_score(metadata)
        
        # Prüfe Score
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0)
    
    def test_calculate_video_score_without_raw_api_data(self):
        """Testet Score-Berechnung ohne raw_api_data"""
        # Teste Metadaten ohne raw_api_data
        metadata = {
            "video_id": "test_no_raw",
            "author_username": "user1",
            "play_count": 1000,
            "digg_count": 100,
            "comment_count": 20,
            "share_count": 10
        }
        
        # Teste Score-Berechnung
        score = self.analyzer.calculate_video_score(metadata)
        
        # Prüfe Score
        self.assertIsInstance(score, float)
        self.assertGreaterEqual(score, 0)
    
    def test_calculate_video_score_with_different_weights(self):
        """Testet Score-Berechnung mit verschiedenen Gewichtungen"""
        # Teste Metadaten
        metadata = {
            "video_id": "test1",
            "author_username": "user1",
            "play_count": 1000,
            "digg_count": 100,
            "comment_count": 20,
            "share_count": 10,
            "raw_api_data": {
                "author": {
                    "followerCount": 5000
                },
                "musicMeta": {
                    "playCount": 50000
                }
            }
        }
        
        # Teste mit Standard-Gewichtungen
        score1 = self.analyzer.calculate_video_score(metadata)
        
        # Ändere Gewichtungen
        self.analyzer.weights = {
            "views_weight": 0.6,
            "engagement_weight": 0.3,
            "creator_weight": 0.1,
            "audio_weight": 0.0
        }
        
        # Teste mit neuen Gewichtungen
        score2 = self.analyzer.calculate_video_score(metadata)
        
        # Scores sollten unterschiedlich sein
        self.assertNotEqual(score1, score2)
    
    def test_analyze_all_videos(self):
        """Testet Analyse aller Videos"""
        # Teste Video-Analyse
        result = self.analyzer.analyze_all_videos(threshold=2.0)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(result, dict)
        self.assertIn('total_videos', result)
        self.assertIn('accepted_videos', result)
        self.assertIn('rejected_videos', result)
        self.assertIn('average_score', result)
        self.assertIn('videos', result)
        
        # Prüfe Werte
        self.assertEqual(result['total_videos'], 3)
        self.assertGreaterEqual(result['accepted_videos'], 0)
        self.assertGreaterEqual(result['rejected_videos'], 0)
        self.assertEqual(result['accepted_videos'] + result['rejected_videos'], 3)
        self.assertIsInstance(result['average_score'], float)
        self.assertGreaterEqual(result['average_score'], 0)
        
        # Prüfe Videos-Liste
        videos = result['videos']
        self.assertIsInstance(videos, list)
        self.assertEqual(len(videos), 3)
        
        # Prüfe Video-Struktur
        for video in videos:
            self.assertIn('video_id', video)
            self.assertIn('author_username', video)
            self.assertIn('play_count', video)
            self.assertIn('score', video)
            self.assertIn('decision', video)
            self.assertIn(video['decision'], ['accepted', 'rejected'])
    
    def test_analyze_all_videos_with_high_threshold(self):
        """Testet Video-Analyse mit hohem Schwellenwert"""
        # Teste Video-Analyse mit hohem Schwellenwert
        result = self.analyzer.analyze_all_videos(threshold=10.0)
        
        # Prüfe Ergebnisse
        self.assertEqual(result['total_videos'], 3)
        self.assertEqual(result['accepted_videos'], 0)  # Alle sollten abgelehnt werden
        self.assertEqual(result['rejected_videos'], 3)
    
    def test_analyze_all_videos_with_low_threshold(self):
        """Testet Video-Analyse mit niedrigem Schwellenwert"""
        # Teste Video-Analyse mit niedrigem Schwellenwert
        result = self.analyzer.analyze_all_videos(threshold=0.0)
        
        # Prüfe Ergebnisse
        self.assertEqual(result['total_videos'], 3)
        self.assertEqual(result['accepted_videos'], 3)  # Alle sollten akzeptiert werden
        self.assertEqual(result['rejected_videos'], 0)
    
    def test_analyze_all_videos_no_metadata(self):
        """Testet Video-Analyse ohne Metadaten"""
        # Erstelle Analyzer mit leerem Verzeichnis
        empty_dir = os.path.join(self.temp_dir, "empty_downloads")
        os.makedirs(empty_dir, exist_ok=True)
        os.makedirs(os.path.join(empty_dir, "metadata"), exist_ok=True)
        
        empty_analyzer = MetadataAnalyzer(downloads_dir=empty_dir)
        
        # Teste Video-Analyse
        result = empty_analyzer.analyze_all_videos(threshold=2.0)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(result, dict)
        self.assertIn('error', result)
        self.assertEqual(result['error'], 'Keine Metadaten gefunden')
    
    def test_get_top_performing_videos(self):
        """Testet Abruf der besten Videos"""
        # Teste Abruf der besten Videos
        top_videos = self.analyzer.get_top_performing_videos(limit=2)
        
        # Prüfe Ergebnisse
        self.assertIsInstance(top_videos, list)
        self.assertLessEqual(len(top_videos), 2)
        
        # Prüfe ob Videos nach Score sortiert sind
        if len(top_videos) > 1:
            self.assertGreaterEqual(top_videos[0]['score'], top_videos[1]['score'])
        
        # Prüfe Video-Struktur
        for video in top_videos:
            self.assertIn('video_id', video)
            self.assertIn('author_username', video)
            self.assertIn('play_count', video)
            self.assertIn('score', video)
    
    def test_get_creator_statistics(self):
        """Testet Creator-Statistiken"""
        # Teste Creator-Statistiken
        creator_stats = self.analyzer.get_creator_statistics()
        
        # Prüfe Ergebnisse
        self.assertIsInstance(creator_stats, dict)
        self.assertIn('total_creators', creator_stats)
        self.assertIn('creator_performance', creator_stats)
        self.assertIn('top_creators', creator_stats)
        
        # Prüfe Werte
        self.assertEqual(creator_stats['total_creators'], 3)
        self.assertIsInstance(creator_stats['creator_performance'], dict)
        self.assertIsInstance(creator_stats['top_creators'], list)
        
        # Prüfe Creator-Performance
        creator_performance = creator_stats['creator_performance']
        self.assertIn('user1', creator_performance)
        self.assertIn('user2', creator_performance)
        self.assertIn('user3', creator_performance)
    
    def test_get_engagement_analysis(self):
        """Testet Engagement-Analyse"""
        # Teste Engagement-Analyse
        engagement_analysis = self.analyzer.get_engagement_analysis()
        
        # Prüfe Ergebnisse
        self.assertIsInstance(engagement_analysis, dict)
        self.assertIn('average_engagement_rate', engagement_analysis)
        self.assertIn('engagement_distribution', engagement_analysis)
        self.assertIn('top_engagement_videos', engagement_analysis)
        
        # Prüfe Werte
        self.assertIsInstance(engagement_analysis['average_engagement_rate'], float)
        self.assertGreaterEqual(engagement_analysis['average_engagement_rate'], 0)
        self.assertIsInstance(engagement_analysis['engagement_distribution'], dict)
        self.assertIsInstance(engagement_analysis['top_engagement_videos'], list)
    
    def test_get_score_distribution(self):
        """Testet Score-Verteilung"""
        # Teste Score-Verteilung
        score_distribution = self.analyzer.get_score_distribution()
        
        # Prüfe Ergebnisse
        self.assertIsInstance(score_distribution, dict)
        self.assertIn('score_ranges', score_distribution)
        self.assertIn('distribution_stats', score_distribution)
        
        # Prüfe Werte
        self.assertIsInstance(score_distribution['score_ranges'], dict)
        self.assertIsInstance(score_distribution['distribution_stats'], dict)
        
        # Prüfe Distribution-Stats
        distribution_stats = score_distribution['distribution_stats']
        self.assertIn('min_score', distribution_stats)
        self.assertIn('max_score', distribution_stats)
        self.assertIn('mean_score', distribution_stats)
        self.assertIn('median_score', distribution_stats)
    
    def test_export_analysis_results(self):
        """Testet Export der Analyse-Ergebnisse"""
        # Teste Export
        export_path = os.path.join(self.temp_dir, "analysis_results.json")
        result = self.analyzer.export_analysis_results(export_path)
        
        # Prüfe Ergebnisse
        self.assertTrue(result)
        self.assertTrue(os.path.exists(export_path))
        
        # Prüfe Export-Inhalt
        with open(export_path, 'r', encoding='utf-8') as f:
            exported_data = json.load(f)
        
        self.assertIsInstance(exported_data, dict)
        self.assertIn('analysis_summary', exported_data)
        self.assertIn('videos', exported_data)
        self.assertIn('creator_statistics', exported_data)
        self.assertIn('engagement_analysis', exported_data)
        self.assertIn('score_distribution', exported_data)
    
    def test_export_analysis_results_csv(self):
        """Testet Export der Analyse-Ergebnisse als CSV"""
        # Teste CSV-Export
        export_path = os.path.join(self.temp_dir, "analysis_results.csv")
        result = self.analyzer.export_analysis_results_csv(export_path)
        
        # Prüfe Ergebnisse
        self.assertTrue(result)
        self.assertTrue(os.path.exists(export_path))
        
        # Prüfe CSV-Inhalt
        with open(export_path, 'r', encoding='utf-8') as f:
            csv_content = f.read()
        
        self.assertIn('video_id', csv_content)
        self.assertIn('author_username', csv_content)
        self.assertIn('play_count', csv_content)
        self.assertIn('score', csv_content)
        self.assertIn('decision', csv_content)
    
    def test_error_handling(self):
        """Testet Fehlerbehandlung"""
        # Teste mit ungültigem Verzeichnis
        invalid_analyzer = MetadataAnalyzer(downloads_dir="/invalid/path")
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            metadata = invalid_analyzer.load_all_metadata()
            self.assertIsInstance(metadata, list)
        except Exception as e:
            self.fail(f"load_all_metadata sollte keine Exception werfen: {e}")
        
        try:
            result = invalid_analyzer.analyze_all_videos()
            self.assertIsInstance(result, dict)
        except Exception as e:
            self.fail(f"analyze_all_videos sollte keine Exception werfen: {e}")
    
    def test_performance_monitoring(self):
        """Testet Performance-Monitoring"""
        # Teste Performance-Tracking
        start_time = time.time()
        
        # Simuliere Analyse
        result = self.analyzer.analyze_all_videos(threshold=2.0)
        
        end_time = time.time()
        
        # Prüfe Performance
        self.assertIsInstance(result, dict)
        self.assertLess(end_time - start_time, 5.0)  # Sollte unter 5 Sekunden sein
    
    def test_data_validation(self):
        """Testet Datenvalidierung"""
        # Teste mit ungültigen Metadaten
        invalid_metadata = {
            "video_id": "test_invalid",
            "play_count": "invalid",  # Ungültiger Typ
            "digg_count": -1,  # Negativer Wert
            "comment_count": None,  # None-Wert
            "share_count": "invalid"
        }
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            score = self.analyzer.calculate_video_score(invalid_metadata)
            self.assertIsInstance(score, float)
            self.assertGreaterEqual(score, 0)
        except Exception as e:
            self.fail(f"calculate_video_score sollte keine Exception werfen: {e}")
    
    def test_weight_validation(self):
        """Testet Gewichtungs-Validierung"""
        # Teste mit ungültigen Gewichtungen
        invalid_weights = {
            "views_weight": 1.5,  # > 1.0
            "engagement_weight": -0.1,  # Negativ
            "creator_weight": 0.8,
            "audio_weight": 0.3
        }
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        self.analyzer.weights = invalid_weights
        
        metadata = {
            "video_id": "test1",
            "play_count": 1000,
            "digg_count": 100,
            "comment_count": 20,
            "share_count": 10
        }
        
        try:
            score = self.analyzer.calculate_video_score(metadata)
            self.assertIsInstance(score, float)
        except Exception as e:
            self.fail(f"calculate_video_score sollte keine Exception werfen: {e}")
    
    def test_metadata_file_handling(self):
        """Testet Metadaten-Datei-Behandlung"""
        # Teste mit beschädigter Metadaten-Datei
        metadata_dir = os.path.join(self.temp_downloads_dir, "metadata")
        corrupted_file = os.path.join(metadata_dir, "corrupted_metadata.json")
        
        with open(corrupted_file, 'w', encoding='utf-8') as f:
            f.write("invalid json content")
        
        # Sollte beschädigte Datei überspringen
        all_metadata = self.analyzer.load_all_metadata()
        
        # Prüfe Ergebnisse
        self.assertIsInstance(all_metadata, list)
        self.assertEqual(len(all_metadata), 3)  # Nur gültige Dateien
    
    def test_score_calculation_edge_cases(self):
        """Testet Score-Berechnung Edge Cases"""
        # Teste Edge Cases
        edge_cases = [
            # Sehr hohe Werte
            {
                "video_id": "test_high",
                "play_count": 10000000,
                "digg_count": 1000000,
                "comment_count": 100000,
                "share_count": 50000,
                "raw_api_data": {
                    "author": {"followerCount": 1000000},
                    "musicMeta": {"playCount": 5000000}
                }
            },
            # Sehr niedrige Werte
            {
                "video_id": "test_low",
                "play_count": 1,
                "digg_count": 0,
                "comment_count": 0,
                "share_count": 0,
                "raw_api_data": {
                    "author": {"followerCount": 1},
                    "musicMeta": {"playCount": 1}
                }
            },
            # Fehlende Werte
            {
                "video_id": "test_missing",
                "play_count": None,
                "digg_count": None,
                "comment_count": None,
                "share_count": None
            }
        ]
        
        for metadata in edge_cases:
            try:
                score = self.analyzer.calculate_video_score(metadata)
                self.assertIsInstance(score, float)
                self.assertGreaterEqual(score, 0)
            except Exception as e:
                self.fail(f"calculate_video_score sollte keine Exception werfen: {e}")


if __name__ == '__main__':
    unittest.main()
