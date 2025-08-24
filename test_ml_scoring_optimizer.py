#!/usr/bin/env python3
"""
Tests für das ml_scoring_optimizer.py Modul
Testet Machine Learning Scoring-Optimierung und Hyperparameter-Tuning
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

# Füge src zum Python-Pfad hinzu
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from ml_scoring_optimizer import MLScoringOptimizer, ScoringWeights

class TestScoringWeights(unittest.TestCase):
    """Test-Klasse für ScoringWeights"""
    
    def test_scoring_weights_creation(self):
        """Testet ScoringWeights-Erstellung"""
        weights = ScoringWeights(
            anr_weight=0.6,
            cbr_weight=0.3,
            engagement_weight=0.1
        )
        
        self.assertEqual(weights.anr_weight, 0.6)
        self.assertEqual(weights.cbr_weight, 0.3)
        self.assertEqual(weights.engagement_weight, 0.1)
    
    def test_scoring_weights_defaults(self):
        """Testet ScoringWeights-Standardwerte"""
        weights = ScoringWeights()
        
        self.assertEqual(weights.anr_weight, 0.5)
        self.assertEqual(weights.cbr_weight, 0.3)
        self.assertEqual(weights.engagement_weight, 0.2)
    
    def test_scoring_weights_to_dict(self):
        """Testet ScoringWeights zu Dictionary-Konvertierung"""
        weights = ScoringWeights(
            anr_weight=0.7,
            cbr_weight=0.2,
            engagement_weight=0.1
        )
        
        weights_dict = weights.to_dict()
        
        self.assertIsInstance(weights_dict, dict)
        self.assertEqual(weights_dict['anr_weight'], 0.7)
        self.assertEqual(weights_dict['cbr_weight'], 0.2)
        self.assertEqual(weights_dict['engagement_weight'], 0.1)
    
    def test_scoring_weights_from_dict(self):
        """Testet ScoringWeights aus Dictionary-Erstellung"""
        weights_dict = {
            'anr_weight': 0.8,
            'cbr_weight': 0.15,
            'engagement_weight': 0.05
        }
        
        weights = ScoringWeights.from_dict(weights_dict)
        
        self.assertEqual(weights.anr_weight, 0.8)
        self.assertEqual(weights.cbr_weight, 0.15)
        self.assertEqual(weights.engagement_weight, 0.05)
    
    def test_scoring_weights_validation(self):
        """Testet ScoringWeights-Validierung"""
        # Gültige Gewichtungen (Summe = 1.0)
        valid_weights = [
            ScoringWeights(0.5, 0.3, 0.2),
            ScoringWeights(0.8, 0.15, 0.05),
            ScoringWeights(0.33, 0.33, 0.34)
        ]
        
        for weights in valid_weights:
            total = weights.anr_weight + weights.cbr_weight + weights.engagement_weight
            self.assertAlmostEqual(total, 1.0, places=2)


class TestMLScoringOptimizer(unittest.TestCase):
    """Test-Klasse für MLScoringOptimizer"""
    
    def setUp(self):
        """Setup für jeden Test"""
        # Erstelle temporäre Verzeichnisse und Dateien
        self.temp_dir = tempfile.mkdtemp()
        self.temp_db_path = os.path.join(self.temp_dir, "test_ml_optimizer.db")
        
        # Erstelle Test-Datenbank
        self._create_test_database()
        
        # Initialisiere MLScoringOptimizer
        self.optimizer = MLScoringOptimizer(db_path=self.temp_db_path)
    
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
    
    def test_ml_scoring_optimizer_initialization(self):
        """Testet MLScoringOptimizer-Initialisierung"""
        self.assertIsNotNone(self.optimizer)
        self.assertEqual(self.optimizer.db_path, self.temp_db_path)
        self.assertIsNone(self.optimizer.model)
        self.assertIsNotNone(self.optimizer.scaler)
        self.assertIsInstance(self.optimizer.feature_names, list)
        self.assertGreater(len(self.optimizer.feature_names), 0)
    
    def test_load_training_data(self):
        """Testet Laden von Trainingsdaten"""
        # Teste Datenladen
        X, y = self.optimizer.load_training_data(lookback_days=30)
        
        # Prüfe Daten
        self.assertIsInstance(X, np.ndarray)
        self.assertIsInstance(y, np.ndarray)
        self.assertEqual(X.shape[0], y.shape[0])  # Gleiche Anzahl Samples
        self.assertEqual(X.shape[1], len(self.optimizer.feature_names))  # Korrekte Feature-Anzahl
        
        # Prüfe ob Daten nicht leer sind
        self.assertGreater(X.shape[0], 0)
        self.assertGreater(X.shape[1], 0)
    
    def test_load_training_data_insufficient_data(self):
        """Testet Datenladen mit unzureichenden Daten"""
        # Erstelle Optimizer mit leerer Datenbank
        empty_db_path = os.path.join(self.temp_dir, "empty.db")
        empty_optimizer = MLScoringOptimizer(db_path=empty_db_path)
        
        # Sollte Exception werfen bei unzureichenden Daten
        with self.assertRaises(ValueError):
            empty_optimizer.load_training_data(lookback_days=30)
    
    def test_train_model(self):
        """Testet Modell-Training"""
        # Teste Modell-Training
        result = self.optimizer.train_model(lookback_days=30)
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        self.assertIn('model_performance', result)
        self.assertIn('training_time', result)
        
        # Prüfe ob Modell trainiert wurde
        if result['success']:
            self.assertIsNotNone(self.optimizer.model)
            self.assertIn('r2_score', result['model_performance'])
            self.assertIn('mse', result['model_performance'])
            self.assertIn('cross_val_score', result['model_performance'])
    
    @patch('ml_scoring_optimizer.RandomForestRegressor')
    def test_train_model_with_mock(self, mock_rf):
        """Testet Modell-Training mit Mock"""
        # Mock RandomForestRegressor
        mock_model = Mock()
        mock_model.fit.return_value = None
        mock_model.score.return_value = 0.85
        mock_rf.return_value = mock_model
        
        # Teste Training
        result = self.optimizer.train_model(lookback_days=30)
        
        # Prüfe ob Modell aufgerufen wurde
        mock_model.fit.assert_called_once()
        mock_model.score.assert_called()
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
    
    def test_optimize_weights(self):
        """Testet Gewichtungs-Optimierung"""
        # Teste Gewichtungs-Optimierung
        result = self.optimizer.optimize_weights(lookback_days=30, n_trials=5)
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        self.assertIn('best_weights', result)
        self.assertIn('optimization_time', result)
        
        # Prüfe optimierte Gewichtungen
        if result['success']:
            best_weights = result['best_weights']
            self.assertIsInstance(best_weights, ScoringWeights)
            self.assertGreaterEqual(best_weights.anr_weight, 0)
            self.assertLessEqual(best_weights.anr_weight, 1)
            self.assertGreaterEqual(best_weights.cbr_weight, 0)
            self.assertLessEqual(best_weights.cbr_weight, 1)
            self.assertGreaterEqual(best_weights.engagement_weight, 0)
            self.assertLessEqual(best_weights.engagement_weight, 1)
    
    @patch('ml_scoring_optimizer.optuna')
    def test_optimize_weights_with_mock(self, mock_optuna):
        """Testet Gewichtungs-Optimierung mit Mock"""
        # Mock Optuna
        mock_study = Mock()
        mock_study.optimize.return_value = None
        mock_study.best_params = {
            'anr_weight': 0.6,
            'cbr_weight': 0.3,
            'engagement_weight': 0.1
        }
        mock_study.best_value = 0.85
        mock_optuna.create_study.return_value = mock_study
        
        # Teste Optimierung
        result = self.optimizer.optimize_weights(lookback_days=30, n_trials=5)
        
        # Prüfe ob Optuna aufgerufen wurde
        mock_optuna.create_study.assert_called_once()
        mock_study.optimize.assert_called_once()
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        if result['success']:
            self.assertIsInstance(result['best_weights'], ScoringWeights)
    
    def test_evaluate_weights(self):
        """Testet Gewichtungs-Evaluierung"""
        # Teste verschiedene Gewichtungen
        weights1 = ScoringWeights(0.5, 0.3, 0.2)
        weights2 = ScoringWeights(0.7, 0.2, 0.1)
        
        # Teste Evaluierung
        score1 = self.optimizer.evaluate_weights(weights1, lookback_days=30)
        score2 = self.optimizer.evaluate_weights(weights2, lookback_days=30)
        
        # Prüfe Scores
        self.assertIsInstance(score1, float)
        self.assertIsInstance(score2, float)
        self.assertGreaterEqual(score1, 0)
        self.assertGreaterEqual(score2, 0)
    
    def test_predict_score(self):
        """Testet Score-Vorhersage"""
        # Trainiere Modell zuerst
        self.optimizer.train_model(lookback_days=30)
        
        if self.optimizer.model is not None:
            # Teste Vorhersage
            video_features = np.array([[
                1000.0,  # views_per_hour
                0.15,    # engagement_rate
                5,       # follower_decile
                2.0,     # age_hours
                0.8,     # creator_reliability
                1000,    # views
                100,     # likes
                20,      # comments
                10       # shares
            ]])
            
            predicted_score = self.optimizer.predict_score(video_features)
            
            # Prüfe Vorhersage
            self.assertIsInstance(predicted_score, float)
            self.assertGreaterEqual(predicted_score, 0)
    
    def test_save_model(self):
        """Testet Modell-Speicherung"""
        # Trainiere Modell zuerst
        self.optimizer.train_model(lookback_days=30)
        
        if self.optimizer.model is not None:
            # Teste Modell-Speicherung
            model_path = os.path.join(self.temp_dir, "test_model.pkl")
            result = self.optimizer.save_model(model_path)
            
            # Prüfe ob Modell gespeichert wurde
            self.assertTrue(result)
            self.assertTrue(os.path.exists(model_path))
    
    def test_load_model(self):
        """Testet Modell-Laden"""
        # Trainiere und speichere Modell zuerst
        self.optimizer.train_model(lookback_days=30)
        
        if self.optimizer.model is not None:
            model_path = os.path.join(self.temp_dir, "test_model.pkl")
            self.optimizer.save_model(model_path)
            
            # Erstelle neuen Optimizer und lade Modell
            new_optimizer = MLScoringOptimizer(db_path=self.temp_db_path)
            result = new_optimizer.load_model(model_path)
            
            # Prüfe ob Modell geladen wurde
            self.assertTrue(result)
            self.assertIsNotNone(new_optimizer.model)
    
    def test_get_feature_importance(self):
        """Testet Feature-Importance-Berechnung"""
        # Trainiere Modell zuerst
        self.optimizer.train_model(lookback_days=30)
        
        if self.optimizer.model is not None:
            # Teste Feature-Importance
            importance = self.optimizer.get_feature_importance()
            
            # Prüfe Importance
            self.assertIsInstance(importance, dict)
            self.assertEqual(len(importance), len(self.optimizer.feature_names))
            
            # Prüfe ob alle Features Importance haben
            for feature in self.optimizer.feature_names:
                self.assertIn(feature, importance)
                self.assertGreaterEqual(importance[feature], 0)
    
    def test_cross_validate_model(self):
        """Testet Cross-Validation"""
        # Teste Cross-Validation
        cv_scores = self.optimizer.cross_validate_model(lookback_days=30, cv_folds=3)
        
        # Prüfe CV-Scores
        self.assertIsInstance(cv_scores, dict)
        self.assertIn('mean_score', cv_scores)
        self.assertIn('std_score', cv_scores)
        self.assertIn('scores', cv_scores)
        
        # Prüfe Score-Werte
        self.assertIsInstance(cv_scores['mean_score'], float)
        self.assertIsInstance(cv_scores['std_score'], float)
        self.assertIsInstance(cv_scores['scores'], list)
        self.assertGreater(len(cv_scores['scores']), 0)
    
    def test_compare_models(self):
        """Testet Modell-Vergleich"""
        # Teste Modell-Vergleich
        comparison = self.optimizer.compare_models(lookback_days=30)
        
        # Prüfe Vergleich
        self.assertIsInstance(comparison, dict)
        self.assertIn('models', comparison)
        self.assertIn('best_model', comparison)
        self.assertIn('comparison_table', comparison)
        
        # Prüfe Modelle
        models = comparison['models']
        self.assertIsInstance(models, list)
        self.assertGreater(len(models), 0)
        
        # Prüfe jedes Modell
        for model_info in models:
            self.assertIn('name', model_info)
            self.assertIn('r2_score', model_info)
            self.assertIn('mse', model_info)
            self.assertIn('training_time', model_info)
    
    def test_hyperparameter_tuning(self):
        """Testet Hyperparameter-Tuning"""
        # Teste Hyperparameter-Tuning
        result = self.optimizer.hyperparameter_tuning(lookback_days=30, n_trials=5)
        
        # Prüfe Ergebnis
        self.assertIsInstance(result, dict)
        self.assertIn('success', result)
        self.assertIn('best_params', result)
        self.assertIn('best_score', result)
        self.assertIn('tuning_time', result)
        
        # Prüfe beste Parameter
        if result['success']:
            best_params = result['best_params']
            self.assertIsInstance(best_params, dict)
            self.assertGreater(len(best_params), 0)
    
    def test_error_handling(self):
        """Testet Fehlerbehandlung"""
        # Teste mit ungültiger Datenbank
        invalid_optimizer = MLScoringOptimizer(db_path="/invalid/path/database.db")
        
        # Sollte keine Exception werfen, sondern mit Fehlern umgehen
        try:
            result = invalid_optimizer.train_model()
            self.assertIsInstance(result, dict)
            self.assertIn('success', result)
        except Exception as e:
            self.fail(f"train_model sollte keine Exception werfen: {e}")
    
    def test_performance_monitoring(self):
        """Testet Performance-Monitoring"""
        # Teste Performance-Tracking
        start_time = time.time()
        
        # Simuliere Training
        result = self.optimizer.train_model(lookback_days=30)
        
        end_time = time.time()
        
        # Prüfe Performance-Metriken
        self.assertIn('training_time', result)
        self.assertGreater(result['training_time'], 0)
        self.assertLess(result['training_time'], end_time - start_time + 1)  # Toleranz
    
    def test_data_preprocessing(self):
        """Testet Datenvorverarbeitung"""
        # Teste Datenvorverarbeitung
        X, y = self.optimizer.load_training_data(lookback_days=30)
        
        # Prüfe Datenqualität
        self.assertFalse(np.isnan(X).any())  # Keine NaN-Werte
        self.assertFalse(np.isinf(X).any())  # Keine Inf-Werte
        self.assertFalse(np.isnan(y).any())  # Keine NaN-Werte in Targets
        
        # Prüfe Datenform
        self.assertEqual(X.ndim, 2)  # 2D-Array
        self.assertEqual(y.ndim, 1)  # 1D-Array
        self.assertEqual(X.shape[0], y.shape[0])  # Gleiche Anzahl Samples
    
    def test_model_persistence(self):
        """Testet Modell-Persistierung"""
        # Trainiere Modell
        self.optimizer.train_model(lookback_days=30)
        
        if self.optimizer.model is not None:
            # Teste Speichern und Laden
            model_path = os.path.join(self.temp_dir, "persistent_model.pkl")
            
            # Speichern
            save_result = self.optimizer.save_model(model_path)
            self.assertTrue(save_result)
            
            # Laden
            new_optimizer = MLScoringOptimizer(db_path=self.temp_db_path)
            load_result = new_optimizer.load_model(model_path)
            self.assertTrue(load_result)
            
            # Prüfe ob Modell funktioniert
            self.assertIsNotNone(new_optimizer.model)
            
            # Teste Vorhersage mit geladenem Modell
            video_features = np.array([[
                1000.0, 0.15, 5, 2.0, 0.8, 1000, 100, 20, 10
            ]])
            
            predicted_score = new_optimizer.predict_score(video_features)
            self.assertIsInstance(predicted_score, float)


if __name__ == '__main__':
    unittest.main()
