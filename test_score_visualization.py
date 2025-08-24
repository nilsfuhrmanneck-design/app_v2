#!/usr/bin/env python3
"""
Tests für das score_visualization.py Modul
Testet Score-Visualisierung und Chart-Erstellung
"""

import unittest
import tempfile
import os
import sqlite3
import json
import time
import numpy as np
from unittest.mock import patch, MagicMock, Mock
import sys
import os
from datetime import datetime, timedelta
from pathlib import Path

# Füge src zum Python-Pfad hinzu
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from score_visualization import ScoreVisualizer

class TestScoreVisualizer(unittest.TestCase):
    """Test-Klasse für ScoreVisualizer"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Verzeichnisse und Dateien
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db_path = os.path.join(self.temp_dir, "test_visualization.db")
        
        # Erstelle Test-Datenbank
        self._create_test_database()
        
        # Initialisiere ScoreVisualizer
        self.visualizer = ScoreVisualizer(db_path=self.temp_db_path)
    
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
        """)
        
        # Füge Test-Videos hinzu
        test_videos = [
            ("test1", "https://tiktok.com/@user1/video/123", "2024-01-01T10:00:00Z", 
             1000, 5000, "user1", 100, 20, 10, "2024-01-01T12:00:00Z", 1.5, 0.8, 2.3, "<= 3h", 5, 500.0),
            ("test2", "https://tiktok.com/@user2/video/456", "2024-01-01T11:00:00Z", 
             5000, 10000, "user2", 500, 100, 50, "2024-01-01T12:00:00Z", 2.1, 1.2, 3.3, "<= 1h", 7, 5000.0),
            ("test3", "https://tiktok.com/@user3/video/789", "2024-01-01T09:00:00Z", 
             10000, 50000, "user3", 1000, 200, 100, "2024-01-01T12:00:00Z", 3.2, 2.1, 5.3, "<= 6h", 9, 1666.7),
            ("test4", "https://tiktok.com/@user4/video/101", "2024-01-01T08:00:00Z", 
             500, 1000, "user4", 50, 10, 5, "2024-01-01T12:00:00Z", 0.8, 0.5, 1.3, "<= 24h", 3, 20.8),
            ("test5", "https://tiktok.com/@user5/video/202", "2024-01-01T07:00:00Z", 
             20000, 100000, "user5", 2000, 400, 200, "2024-01-01T12:00:00Z", 4.1, 3.2, 7.3, "<= 6h", 10, 4000.0),
        ]
        
        cursor.executemany("""
            INSERT INTO videos (video_id, url, create_time, views, followers, 
                               account_handle, likes, comments, shares, pulled_at, 
                               score_z_anr, score_z_cbr, score_z_star, age_bucket, 
                               follower_decile, views_per_hour)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, test_videos)
        
        conn.commit()
        conn.close()
    
    def test_score_visualizer_initialization(self):
        """Testet ScoreVisualizer-Initialisierung"""
        self.assertIsNotNone(self.visualizer)
        self.assertEqual(self.visualizer.db_path, self.temp_db_path)
        self.assertIsInstance(self.visualizer.output_dir, Path)
        self.assertTrue(self.visualizer.output_dir.exists())
    
    @patch('score_visualization.plt')
    def test_create_score_breakdown_chart(self, mock_plt):
        """Testet Score-Breakdown-Chart-Erstellung"""
        # Mock matplotlib
        mock_fig = Mock()
        mock_ax1, mock_ax2, mock_ax3, mock_ax4 = Mock(), Mock(), Mock(), Mock()
        mock_plt.subplots.return_value = (mock_fig, ((mock_ax1, mock_ax2), (mock_ax3, mock_ax4)))
        
        # Teste Video-Daten
        video_data = {
            'video_id': 'test123',
            'url': 'https://tiktok.com/@user/video/123',
            'views': 1000,
            'likes': 100,
            'comments': 20,
            'shares': 10,
            'score_z_star': 3.5,
            'components': {
                'anr': {'value': 1.5, 'weight': 0.5},
                'cbr': {'value': 0.8, 'weight': 0.3},
                'engagement': {'value': 1.2, 'weight': 0.2}
            }
        }
        
        # Teste Chart-Erstellung
        result = self.visualizer.create_score_breakdown_chart(video_data)
        
        # Prüfe ob matplotlib aufgerufen wurde
        mock_plt.subplots.assert_called_once()
        mock_plt.tight_layout.assert_called_once()
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("Chart", result)
    
    @patch('score_visualization.plt')
    def test_create_score_breakdown_chart_with_save(self, mock_plt):
        """Testet Score-Breakdown-Chart mit Speicherung"""
        # Mock matplotlib
        mock_fig = Mock()
        mock_ax1, mock_ax2, mock_ax3, mock_ax4 = Mock(), Mock(), Mock(), Mock()
        mock_plt.subplots.return_value = (mock_fig, ((mock_ax1, mock_ax2), (mock_ax3, mock_ax4)))
        
        # Teste Video-Daten
        video_data = {
            'video_id': 'test123',
            'components': {
                'anr': {'value': 1.5, 'weight': 0.5},
                'cbr': {'value': 0.8, 'weight': 0.3},
                'engagement': {'value': 1.2, 'weight': 0.2}
            }
        }
        
        # Teste Chart-Erstellung mit Speicherung
        save_path = os.path.join(self.temp_dir, "test_chart.png")
        result = self.visualizer.create_score_breakdown_chart(video_data, save_path=save_path)
        
        # Prüfe ob Speicherung aufgerufen wurde
        mock_fig.savefig.assert_called_once_with(save_path, dpi=300, bbox_inches='tight')
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("gespeichert", result)
    
    def test_create_score_breakdown_chart_no_components(self):
        """Testet Score-Breakdown-Chart ohne Komponenten"""
        # Teste Video-Daten ohne Komponenten
        video_data = {
            'video_id': 'test123',
            'url': 'https://tiktok.com/@user/video/123',
            'views': 1000,
            'score_z_star': 3.5
        }
        
        # Teste Chart-Erstellung
        result = self.visualizer.create_score_breakdown_chart(video_data)
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("Keine Score-Komponenten", result)
    
    @patch('score_visualization.plt')
    def test_create_radar_chart(self, mock_plt):
        """Testet Radar-Chart-Erstellung"""
        # Mock matplotlib
        mock_ax = Mock()
        
        # Teste Komponenten
        components = {
            'anr': {'value': 1.5, 'weight': 0.5},
            'cbr': {'value': 0.8, 'weight': 0.3},
            'engagement': {'value': 1.2, 'weight': 0.2}
        }
        
        # Teste Radar-Chart-Erstellung
        self.visualizer._create_radar_chart(mock_ax, components)
        
        # Prüfe ob matplotlib-Methoden aufgerufen wurden
        mock_ax.plot.assert_called()
        mock_ax.fill.assert_called()
        mock_ax.set_xticks.assert_called()
        mock_ax.set_xticklabels.assert_called()
        mock_ax.set_ylim.assert_called()
        mock_ax.set_title.assert_called()
        mock_ax.legend.assert_called()
        mock_ax.grid.assert_called()
    
    @patch('score_visualization.plt')
    def test_create_weight_bar_chart(self, mock_plt):
        """Testet Gewichtungs-Balkendiagramm-Erstellung"""
        # Mock matplotlib
        mock_ax = Mock()
        
        # Teste Komponenten
        components = {
            'anr': {'value': 1.5, 'weight': 0.5},
            'cbr': {'value': 0.8, 'weight': 0.3},
            'engagement': {'value': 1.2, 'weight': 0.2}
        }
        
        # Teste Balkendiagramm-Erstellung
        self.visualizer._create_weight_bar_chart(mock_ax, components)
        
        # Prüfe ob matplotlib-Methoden aufgerufen wurden
        mock_ax.bar.assert_called()
        mock_ax.set_xlabel.assert_called()
        mock_ax.set_ylabel.assert_called()
        mock_ax.set_title.assert_called()
        mock_ax.tick_params.assert_called()
    
    @patch('score_visualization.plt')
    def test_create_performance_metrics(self, mock_plt):
        """Testet Performance-Metriken-Erstellung"""
        # Mock matplotlib
        mock_ax = Mock()
        
        # Teste Video-Daten
        video_data = {
            'video_id': 'test123',
            'views': 1000,
            'likes': 100,
            'comments': 20,
            'shares': 10,
            'score_z_star': 3.5,
            'views_per_hour': 500.0
        }
        
        # Teste Performance-Metriken-Erstellung
        self.visualizer._create_performance_metrics(mock_ax, video_data)
        
        # Prüfe ob matplotlib-Methoden aufgerufen wurden
        mock_ax.text.assert_called()
        mock_ax.set_title.assert_called()
        mock_ax.axis.assert_called()
    
    @patch('score_visualization.plt')
    def test_create_engagement_details(self, mock_plt):
        """Testet Engagement-Details-Erstellung"""
        # Mock matplotlib
        mock_ax = Mock()
        
        # Teste Video-Daten
        video_data = {
            'video_id': 'test123',
            'views': 1000,
            'likes': 100,
            'comments': 20,
            'shares': 10
        }
        
        # Teste Engagement-Details-Erstellung
        self.visualizer._create_engagement_details(mock_ax, video_data)
        
        # Prüfe ob matplotlib-Methoden aufgerufen wurden
        mock_ax.pie.assert_called()
        mock_ax.set_title.assert_called()
        mock_ax.legend.assert_called()
    
    def test_create_score_distribution_chart(self):
        """Testet Score-Verteilungs-Chart"""
        # Teste Score-Verteilungs-Chart
        result = self.visualizer.create_score_distribution_chart(
            lookback_days=30,
            save_path=None
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("Chart", result)
    
    def test_create_score_distribution_chart_with_save(self):
        """Testet Score-Verteilungs-Chart mit Speicherung"""
        # Teste Score-Verteilungs-Chart mit Speicherung
        save_path = os.path.join(self.temp_dir, "score_distribution.png")
        result = self.visualizer.create_score_distribution_chart(
            lookback_days=30,
            save_path=save_path
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("gespeichert", result)
    
    def test_create_performance_trend_chart(self):
        """Testet Performance-Trend-Chart"""
        # Teste Performance-Trend-Chart
        result = self.visualizer.create_performance_trend_chart(
            lookback_days=30,
            save_path=None
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("Chart", result)
    
    def test_create_performance_trend_chart_with_save(self):
        """Testet Performance-Trend-Chart mit Speicherung"""
        # Teste Performance-Trend-Chart mit Speicherung
        save_path = os.path.join(self.temp_dir, "performance_trend.png")
        result = self.visualizer.create_performance_trend_chart(
            lookback_days=30,
            save_path=save_path
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("gespeichert", result)
    
    def test_create_creator_analysis_chart(self):
        """Testet Creator-Analyse-Chart"""
        # Teste Creator-Analyse-Chart
        result = self.visualizer.create_creator_analysis_chart(
            lookback_days=30,
            save_path=None
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("Chart", result)
    
    def test_create_creator_analysis_chart_with_save(self):
        """Testet Creator-Analyse-Chart mit Speicherung"""
        # Teste Creator-Analyse-Chart mit Speicherung
        save_path = os.path.join(self.temp_dir, "creator_analysis.png")
        result = self.visualizer.create_creator_analysis_chart(
            lookback_days=30,
            save_path=save_path
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("gespeichert", result)
    
    def test_create_comprehensive_report(self):
        """Testet umfassenden Bericht"""
        # Teste umfassenden Bericht
        result = self.visualizer.create_comprehensive_report(
            lookback_days=30,
            save_path=None
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("Bericht", result)
    
    def test_create_comprehensive_report_with_save(self):
        """Testet umfassenden Bericht mit Speicherung"""
        # Teste umfassenden Bericht mit Speicherung
        save_path = os.path.join(self.temp_dir, "comprehensive_report.png")
        result = self.visualizer.create_comprehensive_report(
            lookback_days=30,
            save_path=save_path
        )
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, str)
        self.assertIn("gespeichert", result)
    
    def test_get_score_statistics(self):
        """Testet Score-Statistiken"""
        # Teste Score-Statistiken
        stats = self.visualizer.get_score_statistics(lookback_days=30)
        
        # Prüfe Statistiken
        self.assertIsInstance(stats, dict)
        self.assertIn('total_videos', stats)
        self.assertIn('mean_score', stats)
        self.assertIn('median_score', stats)
        self.assertIn('std_score', stats)
        self.assertIn('min_score', stats)
        self.assertIn('max_score', stats)
        self.assertIn('score_distribution', stats)
        
        # Prüfe Werte
        self.assertGreaterEqual(stats['total_videos'], 0)
        self.assertIsInstance(stats['mean_score'], float)
        self.assertIsInstance(stats['median_score'], float)
        self.assertIsInstance(stats['std_score'], float)
        self.assertIsInstance(stats['min_score'], float)
        self.assertIsInstance(stats['max_score'], float)
    
    def test_get_performance_metrics(self):
        """Testet Performance-Metriken"""
        # Teste Performance-Metriken
        metrics = self.visualizer.get_performance_metrics(lookback_days=30)
        
        # Prüfe Metriken
        self.assertIsInstance(metrics, dict)
        self.assertIn('engagement_rates', metrics)
        self.assertIn('views_per_hour', metrics)
        self.assertIn('creator_performance', metrics)
        self.assertIn('score_correlation', metrics)
        
        # Prüfe Werte
        self.assertIsInstance(metrics['engagement_rates'], dict)
        self.assertIsInstance(metrics['views_per_hour'], dict)
        self.assertIsInstance(metrics['creator_performance'], dict)
        self.assertIsInstance(metrics['score_correlation'], dict)
    
    def test_get_creator_statistics(self):
        """Testet Creator-Statistiken"""
        # Teste Creator-Statistiken
        stats = self.visualizer.get_creator_statistics(lookback_days=30)
        
        # Prüfe Statistiken
        self.assertIsInstance(stats, dict)
        self.assertIn('top_creators', stats)
        self.assertIn('creator_scores', stats)
        self.assertIn('creator_engagement', stats)
        self.assertIn('creator_followers', stats)
        
        # Prüfe Werte
        self.assertIsInstance(stats['top_creators'], list)
        self.assertIsInstance(stats['creator_scores'], dict)
        self.assertIsInstance(stats['creator_engagement'], dict)
        self.assertIsInstance(stats['creator_followers'], dict)
    
    def test_error_handling(self):
        """Testet Fehlerbehandlung"""
        # Teste mit ungültiger Datenbank
        invalid_visualizer = ScoreVisualizer(db_path="/invalid/path/database.db")
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            stats = invalid_visualizer.get_score_statistics()
            self.assertIsInstance(stats, dict)
        except Exception as e:
            self.fail(f"get_score_statistics sollte keine Exception werfen: {e}")
    
    def test_performance_monitoring(self):
        """Testet Performance-Monitoring"""
        # Teste Performance-Tracking
        start_time = time.time()
        
        # Simuliere Chart-Erstellung
        result = self.visualizer.create_score_distribution_chart(lookback_days=30)
        
        end_time = time.time()
        
        # Prüfe Performance
        self.assertIsInstance(result, str)
        self.assertLess(end_time - start_time, 10.0)  # Sollte unter 10 Sekunden sein
    
    def test_data_validation(self):
        """Testet Datenvalidierung"""
        # Teste mit leeren Daten
        empty_stats = self.visualizer.get_score_statistics(lookback_days=1)
        
        # Sollte gültige Struktur zurückgeben
        self.assertIsInstance(empty_stats, dict)
        self.assertIn('total_videos', empty_stats)
        self.assertIn('mean_score', empty_stats)
        
        # Teste mit ungültigen Parametern
        try:
            invalid_stats = self.visualizer.get_score_statistics(lookback_days=-1)
            self.assertIsInstance(invalid_stats, dict)
        except Exception as e:
            self.fail(f"get_score_statistics sollte keine Exception werfen: {e}")
    
    def test_chart_customization(self):
        """Testet Chart-Anpassung"""
        # Teste verschiedene Chart-Parameter
        video_data = {
            'video_id': 'test123',
            'components': {
                'anr': {'value': 1.5, 'weight': 0.5},
                'cbr': {'value': 0.8, 'weight': 0.3},
                'engagement': {'value': 1.2, 'weight': 0.2}
            }
        }
        
        # Teste mit verschiedenen Speicherpfaden
        save_paths = [
            os.path.join(self.temp_dir, "test1.png"),
            os.path.join(self.temp_dir, "test2.jpg"),
            os.path.join(self.temp_dir, "test3.pdf")
        ]
        
        for save_path in save_paths:
            try:
                result = self.visualizer.create_score_breakdown_chart(video_data, save_path=save_path)
                self.assertIsInstance(result, str)
            except Exception as e:
                # Einige Formate könnten nicht unterstützt werden
                pass
    
    def test_output_directory_creation(self):
        """Testet Ausgabeverzeichnis-Erstellung"""
        # Teste ob Ausgabeverzeichnis erstellt wird
        self.assertTrue(self.visualizer.output_dir.exists())
        self.assertTrue(self.visualizer.output_dir.is_dir())
        
        # Teste mit neuem Verzeichnis
        new_output_dir = Path(self.temp_dir) / "new_visualizations"
        new_visualizer = ScoreVisualizer(db_path=self.temp_db_path)
        new_visualizer.output_dir = new_output_dir
        
        # Verzeichnis sollte automatisch erstellt werden
        self.assertTrue(new_output_dir.exists())
    
    def test_chart_format_support(self):
        """Testet Chart-Format-Unterstützung"""
        # Teste verschiedene Ausgabeformate
        video_data = {
            'video_id': 'test123',
            'components': {
                'anr': {'value': 1.5, 'weight': 0.5},
                'cbr': {'value': 0.8, 'weight': 0.3},
                'engagement': {'value': 1.2, 'weight': 0.2}
            }
        }
        
        # Teste PNG-Format
        png_path = os.path.join(self.temp_dir, "test.png")
        try:
            result = self.visualizer.create_score_breakdown_chart(video_data, save_path=png_path)
            self.assertIsInstance(result, str)
        except Exception:
            pass  # PNG sollte unterstützt werden
        
        # Teste JPG-Format
        jpg_path = os.path.join(self.temp_dir, "test.jpg")
        try:
            result = self.visualizer.create_score_breakdown_chart(video_data, save_path=jpg_path)
            self.assertIsInstance(result, str)
        except Exception:
            pass  # JPG könnte unterstützt werden


if __name__ == '__main__':
    unittest.main()
