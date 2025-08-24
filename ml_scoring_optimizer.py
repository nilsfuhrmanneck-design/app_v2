#!/usr/bin/env python3
"""
Machine Learning Scoring Optimizer
Automatische Gewichtungsanpassung basierend auf verschiedenen ML-Ansätzen
"""

import numpy as np
import sqlite3
import json
import pickle
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler
import optuna  # Für Hyperparameter-Optimierung

@dataclass
class ScoringWeights:
    """Repräsentiert die Gewichtungen für das Scoring-System"""
    anr_weight: float = 0.5      # Age-Normalized Rate
    cbr_weight: float = 0.3      # Creator Baseline Ratio  
    engagement_weight: float = 0.2  # Engagement Rate
    
    def to_dict(self) -> Dict[str, float]:
        return {
            "anr_weight": self.anr_weight,
            "cbr_weight": self.cbr_weight,
            "engagement_weight": self.engagement_weight
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> 'ScoringWeights':
        return cls(**data)

class MLScoringOptimizer:
    """Machine Learning-basierte Optimierung der Scoring-Gewichtungen"""
    
    def __init__(self, db_path: str = "tiktok_scraper.db"):
        self.db_path = db_path
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = [
            'views_per_hour', 'engagement_rate', 'follower_decile',
            'age_hours', 'creator_reliability', 'views', 'likes', 'comments', 'shares'
        ]
        
    def load_training_data(self, lookback_days: int = 30) -> Tuple[np.ndarray, np.ndarray]:
        """Lädt Trainingsdaten aus der Datenbank"""
        conn = sqlite3.connect(self.db_path)
        
        # Hole Videos mit vollständigen Daten
        query = f"""
        SELECT 
            v.views, v.likes, v.comments, v.shares, v.followers,
            v.score_z_anr, v.score_z_cbr, v.score_z_star,
            v.age_bucket, v.follower_decile, v.views_per_hour,
            v.create_time, v.pulled_at
        FROM videos v
        WHERE v.views IS NOT NULL 
          AND v.likes IS NOT NULL 
          AND v.comments IS NOT NULL 
          AND v.shares IS NOT NULL
          AND v.score_z_star IS NOT NULL
          AND v.create_time >= datetime('now','-{lookback_days} days')
        ORDER BY v.create_time DESC
        """
        
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()
        
        if len(rows) < 50:
            raise ValueError(f"Zu wenig Trainingsdaten: {len(rows)} Videos (mindestens 50 benötigt)")
        
        # Bereite Features vor
        X = []
        y = []
        
        for row in rows:
            views, likes, comments, shares, followers, z_anr, z_cbr, z_star, age_bucket, fdec, vph, create_time, pulled_at = row
            
            # Engagement Rate berechnen
            engagement_rate = (likes + comments + shares) / max(views, 1)
            
            # Alter in Stunden berechnen
            try:
                create_dt = datetime.fromisoformat(create_time.replace('Z', '+00:00'))
                pulled_dt = datetime.fromisoformat(pulled_at.replace('Z', '+00:00'))
                age_hours = (pulled_dt - create_dt).total_seconds() / 3600
            except:
                age_hours = 24.0  # Fallback
            
            # Creator Reliability (basierend auf Anzahl Videos des Creators)
            creator_reliability = self._get_creator_reliability(conn, followers)
            
            # Feature Vector
            features = [
                vph or 0.0,
                engagement_rate,
                fdec or 5,
                age_hours,
                creator_reliability,
                views,
                likes,
                comments,
                shares
            ]
            
            X.append(features)
            y.append(z_star)  # Target: Finaler Score
        
        conn.close()
        
        X = np.array(X)
        y = np.array(y)
        
        # Normalisiere Features
        X_scaled = self.scaler.fit_transform(X)
        
        return X_scaled, y
    
    def _get_creator_reliability(self, conn: sqlite3.Connection, followers: int) -> float:
        """Berechnet Creator-Zuverlässigkeit basierend auf Follower-Zahl"""
        if followers is None:
            return 0.5
        
        # Log-basierte Normalisierung
        return min(np.log10(max(followers, 1)) / 6.0, 1.0)  # 6.0 = log10(1M)
    
    def train_model(self, model_type: str = "random_forest") -> Dict[str, float]:
        """Trainiert ein ML-Modell und optimiert die Gewichtungen"""
        X, y = self.load_training_data()
        
        # Teile Daten auf
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Wähle Modell
        if model_type == "random_forest":
            self.model = RandomForestRegressor(n_estimators=100, random_state=42)
        elif model_type == "gradient_boosting":
            self.model = GradientBoostingRegressor(n_estimators=100, random_state=42)
        elif model_type == "linear":
            self.model = LinearRegression()
        elif model_type == "ridge":
            self.model = Ridge(alpha=1.0)
        else:
            raise ValueError(f"Unbekannter Modelltyp: {model_type}")
        
        # Trainiere Modell
        self.model.fit(X_train, y_train)
        
        # Bewerte Modell
        y_pred = self.model.predict(X_test)
        mse = mean_squared_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)
        
        # Feature Importance (falls verfügbar)
        feature_importance = {}
        if hasattr(self.model, 'feature_importances_'):
            for i, importance in enumerate(self.model.feature_importances_):
                feature_importance[self.feature_names[i]] = float(importance)
        
        # Optimierte Gewichtungen basierend auf Feature Importance
        optimized_weights = self._optimize_weights_from_features(feature_importance)
        
        return {
            "model_type": model_type,
            "mse": mse,
            "r2_score": r2,
            "feature_importance": feature_importance,
            "optimized_weights": optimized_weights,
            "training_samples": len(X_train),
            "test_samples": len(X_test)
        }
    
    def _optimize_weights_from_features(self, feature_importance: Dict[str, float]) -> ScoringWeights:
        """Leitet optimierte Gewichtungen aus Feature Importance ab"""
        # Normalisiere Feature Importance
        total_importance = sum(feature_importance.values())
        if total_importance == 0:
            return ScoringWeights()  # Standard-Gewichtungen
        
        # Mappe Features auf Score-Komponenten
        anr_importance = (
            feature_importance.get('views_per_hour', 0) * 0.7 +
            feature_importance.get('age_hours', 0) * 0.3
        )
        
        cbr_importance = (
            feature_importance.get('creator_reliability', 0) * 0.8 +
            feature_importance.get('follower_decile', 0) * 0.2
        )
        
        engagement_importance = (
            feature_importance.get('engagement_rate', 0) * 0.6 +
            feature_importance.get('likes', 0) * 0.2 +
            feature_importance.get('comments', 0) * 0.1 +
            feature_importance.get('shares', 0) * 0.1
        )
        
        # Normalisiere Gewichtungen
        total_weight = anr_importance + cbr_importance + engagement_importance
        if total_weight == 0:
            return ScoringWeights()
        
        return ScoringWeights(
            anr_weight=anr_importance / total_weight,
            cbr_weight=cbr_importance / total_weight,
            engagement_weight=engagement_importance / total_weight
        )
    
    def optimize_weights_with_optuna(self, n_trials: int = 100) -> Dict[str, any]:
        """Optimiert Gewichtungen mit Optuna (Bayesian Optimization)"""
        X, y = self.load_training_data()
        
        def objective(trial):
            # Definiere Suchraum für Gewichtungen
            anr_weight = trial.suggest_float('anr_weight', 0.1, 0.8)
            cbr_weight = trial.suggest_float('cbr_weight', 0.1, 0.6)
            engagement_weight = trial.suggest_float('engagement_weight', 0.1, 0.5)
            
            # Normalisiere Gewichtungen
            total = anr_weight + cbr_weight + engagement_weight
            anr_weight /= total
            cbr_weight /= total
            engagement_weight /= total
            
            # Berechne gewichteten Score
            z_anr = X[:, 5]  # score_z_anr
            z_cbr = X[:, 6]  # score_z_cbr
            engagement_score = X[:, 1] * 10  # engagement_rate * 10 für Skalierung
            
            predicted_scores = (
                anr_weight * z_anr +
                cbr_weight * z_cbr +
                engagement_weight * engagement_score
            )
            
            # Bewerte mit MSE
            mse = mean_squared_error(y, predicted_scores)
            return mse
        
        # Optuna Study
        study = optuna.create_study(direction='minimize')
        study.optimize(objective, n_trials=n_trials)
        
        # Beste Gewichtungen
        best_params = study.best_params
        total = best_params['anr_weight'] + best_params['cbr_weight'] + best_params['engagement_weight']
        
        optimized_weights = ScoringWeights(
            anr_weight=best_params['anr_weight'] / total,
            cbr_weight=best_params['cbr_weight'] / total,
            engagement_weight=best_params['engagement_weight'] / total
        )
        
        return {
            "optimization_method": "optuna_bayesian",
            "best_score": study.best_value,
            "n_trials": n_trials,
            "optimized_weights": optimized_weights.to_dict(),
            "study_history": study.trials_dataframe().to_dict('records')
        }
    
    def adaptive_weights_update(self, performance_window_days: int = 7) -> Dict[str, any]:
        """Passt Gewichtungen adaptiv basierend auf aktueller Performance an"""
        conn = sqlite3.connect(self.db_path)
        
        # Hole Performance-Daten der letzten Tage
        query = f"""
        SELECT 
            v.score_z_anr, v.score_z_cbr, v.score_z_star,
            v.views, v.likes, v.comments, v.shares,
            v.create_time, v.pulled_at
        FROM videos v
        WHERE v.create_time >= datetime('now','-{performance_window_days} days')
          AND v.score_z_star IS NOT NULL
        ORDER BY v.create_time DESC
        """
        
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()
        
        if len(rows) < 20:
            return {"error": f"Zu wenig Daten für adaptive Anpassung: {len(rows)} Videos"}
        
        # Analysiere Performance-Korrelationen
        correlations = self._analyze_performance_correlations(rows)
        
        # Berechne adaptive Gewichtungen
        adaptive_weights = self._calculate_adaptive_weights(correlations)
        
        conn.close()
        
        return {
            "method": "adaptive_performance",
            "window_days": performance_window_days,
            "samples": len(rows),
            "correlations": correlations,
            "adaptive_weights": adaptive_weights.to_dict()
        }
    
    def _analyze_performance_correlations(self, rows: List[Tuple]) -> Dict[str, float]:
        """Analysiert Korrelationen zwischen Score-Komponenten und Performance"""
        z_anr_scores = []
        z_cbr_scores = []
        engagement_scores = []
        final_scores = []
        
        for row in rows:
            z_anr, z_cbr, z_star, views, likes, comments, shares, create_time, pulled_at = row
            
            # Engagement Score berechnen
            engagement_rate = (likes + comments + shares) / max(views, 1)
            engagement_score = min(engagement_rate * 100, 10.0)
            
            z_anr_scores.append(z_anr or 0)
            z_cbr_scores.append(z_cbr or 0)
            engagement_scores.append(engagement_score)
            final_scores.append(z_star or 0)
        
        # Berechne Korrelationen
        correlations = {}
        correlations['anr_correlation'] = np.corrcoef(z_anr_scores, final_scores)[0, 1]
        correlations['cbr_correlation'] = np.corrcoef(z_cbr_scores, final_scores)[0, 1]
        correlations['engagement_correlation'] = np.corrcoef(engagement_scores, final_scores)[0, 1]
        
        return correlations
    
    def _calculate_adaptive_weights(self, correlations: Dict[str, float]) -> ScoringWeights:
        """Berechnet adaptive Gewichtungen basierend auf Korrelationen"""
        # Normalisiere Korrelationen (mache sie positiv)
        anr_corr = abs(correlations.get('anr_correlation', 0))
        cbr_corr = abs(correlations.get('cbr_correlation', 0))
        engagement_corr = abs(correlations.get('engagement_correlation', 0))
        
        # Fallback auf Standard-Gewichtungen wenn alle Korrelationen 0
        if anr_corr + cbr_corr + engagement_corr == 0:
            return ScoringWeights()
        
        # Normalisiere zu Gewichtungen
        total = anr_corr + cbr_corr + engagement_corr
        
        return ScoringWeights(
            anr_weight=anr_corr / total,
            cbr_weight=cbr_corr / total,
            engagement_weight=engagement_corr / total
        )
    
    def save_model(self, filepath: str):
        """Speichert das trainierte Modell"""
        if self.model is None:
            raise ValueError("Kein Modell zum Speichern vorhanden")
        
        model_data = {
            "model": self.model,
            "scaler": self.scaler,
            "feature_names": self.feature_names,
            "trained_at": datetime.now().isoformat()
        }
        
        with open(filepath, 'wb') as f:
            pickle.dump(model_data, f)
    
    def load_model(self, filepath: str):
        """Lädt ein gespeichertes Modell"""
        with open(filepath, 'rb') as f:
            model_data = pickle.load(f)
        
        self.model = model_data["model"]
        self.scaler = model_data["scaler"]
        self.feature_names = model_data["feature_names"]

# Beispiel-Nutzung
if __name__ == "__main__":
    optimizer = MLScoringOptimizer()
    
    print("🤖 Training ML-Modell...")
    results = optimizer.train_model("random_forest")
    print(f"✅ Training abgeschlossen: R² = {results['r2_score']:.3f}")
    print(f"📊 Optimierte Gewichtungen: {results['optimized_weights']}")
    
    print("\n🔍 Optuna-Optimierung...")
    optuna_results = optimizer.optimize_weights_with_optuna(n_trials=50)
    print(f"✅ Optuna-Optimierung abgeschlossen: MSE = {optuna_results['best_score']:.3f}")
    
    print("\n📈 Adaptive Gewichtungsanpassung...")
    adaptive_results = optimizer.adaptive_weights_update()
    print(f"✅ Adaptive Anpassung: {adaptive_results['adaptive_weights']}")
