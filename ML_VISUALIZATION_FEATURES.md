# 🤖 Machine Learning & 📊 Visualisierungs-Features

## Übersicht

Das TikTok Scraper System wurde um zwei wichtige Features erweitert:

1. **Machine Learning Optimierung**: Automatische Gewichtungsanpassung basierend auf verschiedenen ML-Ansätzen
2. **Score-Visualisierung**: Grafische Darstellung der Score-Komponenten und Performance-Analysen

## 🚀 Installation der neuen Features

### Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

Die neuen Abhängigkeiten umfassen:
- `scikit-learn>=1.3.0` - Machine Learning Algorithmen
- `optuna>=3.4.0` - Hyperparameter-Optimierung
- `pandas>=2.0.0` - Datenanalyse
- `matplotlib>=3.7.0` - Visualisierung
- `seaborn>=0.12.0` - Erweiterte Visualisierung
- `scipy>=1.11.0` - Wissenschaftliche Berechnungen

## 🤖 Machine Learning Optimierung

### Übersicht

Das ML-System optimiert automatisch die Scoring-Gewichtungen basierend auf historischen Daten und verschiedenen Algorithmen.

### Verfügbare ML-Methoden

#### 1. **Feature Importance basierte Optimierung**
- **Algorithmus**: Random Forest, Gradient Boosting
- **Funktion**: Leitet optimale Gewichtungen aus Feature Importance ab
- **Vorteil**: Interpretierbar und robust

#### 2. **Bayesian Optimization (Optuna)**
- **Algorithmus**: Optuna mit verschiedenen Optimierern
- **Funktion**: Optimiert Gewichtungen durch systematische Suche
- **Vorteil**: Sehr präzise, automatische Hyperparameter-Optimierung

#### 3. **Adaptive Performance Anpassung**
- **Algorithmus**: Korrelationsbasierte Anpassung
- **Funktion**: Passt Gewichtungen basierend auf aktueller Performance an
- **Vorteil**: Reagiert auf Trends und Änderungen

### Verwendung in der GUI

1. **Gewichtungen optimieren**: Klicken Sie auf "🔧 Gewichtungen optimieren"
   - Trainiert ein ML-Modell auf historischen Daten
   - Optimiert ANR, CBR und Engagement-Gewichtungen
   - Zeigt R²-Score und MSE für Qualitätsbewertung

2. **Adaptive Anpassung**: Klicken Sie auf "📈 Adaptive Anpassung"
   - Analysiert Performance der letzten 7 Tage
   - Passt Gewichtungen basierend auf Korrelationen an
   - Zeigt detaillierte Korrelations-Analyse

### ML-Konfiguration

```python
# Beispiel: ML-Optimizer verwenden
from ml_scoring_optimizer import MLScoringOptimizer

optimizer = MLScoringOptimizer("tiktok_scraper.db")

# Training mit Random Forest
results = optimizer.train_model("random_forest")
print(f"R²-Score: {results['r2_score']:.3f}")
print(f"Optimierte Gewichtungen: {results['optimized_weights']}")

# Optuna-Optimierung
optuna_results = optimizer.optimize_weights_with_optuna(n_trials=100)
print(f"Beste MSE: {optuna_results['best_score']:.3f}")

# Adaptive Anpassung
adaptive_results = optimizer.adaptive_weights_update(7)
print(f"Adaptive Gewichtungen: {adaptive_results['adaptive_weights']}")
```

## 📊 Score-Visualisierung

### Übersicht

Das Visualisierungssystem erstellt professionelle Charts und Analysen der Scoring-Daten.

### Verfügbare Visualisierungen

#### 1. **Score-Breakdown Chart**
- **Radar-Chart**: Score-Komponenten im Vergleich
- **Balkendiagramm**: Gewichtungen und Werte
- **Performance-Metriken**: Views, Engagement, Gesamt-Score
- **Engagement-Verteilung**: Pie-Chart für Likes/Comments/Shares

#### 2. **Trend-Analyse**
- **Zeitreihen**: Score-Entwicklung über Zeit
- **Komponenten-Vergleich**: ANR vs CBR vs Engagement
- **Engagement-Trend**: Engagement-Rate Entwicklung
- **Score-Verteilung**: Histogramm der Scores

#### 3. **Korrelations-Heatmap**
- **Korrelationsmatrix**: Alle Score-Komponenten
- **Farbkodierung**: Positive/Negative Korrelationen
- **Statistische Signifikanz**: Annotierte Werte

#### 4. **Video-Vergleich**
- **Multi-Video-Analyse**: Vergleich mehrerer Videos
- **Performance-Ranking**: Sortierte Score-Liste
- **Scatter-Plots**: Views vs Engagement
- **Komponenten-Vergleich**: Balkendiagramme

### Verwendung in der GUI

1. **Score-Breakdown**: Klicken Sie auf "🎯 Score-Breakdown"
   - Erstellt detaillierte Analyse des aktuellsten Videos
   - Speichert Chart als `score_breakdown.png`

2. **Trend-Analyse**: Klicken Sie auf "📈 Trend-Analyse"
   - Analysiert Trends der letzten 30 Tage
   - Speichert Chart als `trend_analysis.png`

3. **Korrelations-Heatmap**: Klicken Sie auf "🔥 Korrelations-Heatmap"
   - Erstellt Korrelationsmatrix aller Metriken
   - Speichert Chart als `correlation_heatmap.png`

### Visualisierung-Konfiguration

```python
# Beispiel: Visualizer verwenden
from score_visualization import ScoreVisualizer

visualizer = ScoreVisualizer("tiktok_scraper.db")

# Score-Breakdown für spezifisches Video
video_data = {
    "components": {
        "anr": {"value": 1.2, "weight": 0.5},
        "cbr": {"value": 0.8, "weight": 0.3},
        "engagement": {"value": 1.5, "weight": 0.2}
    },
    "raw_scores": {"total_score": 1.15},
    "metadata": {"views": 50000, "likes": 2500}
}

visualizer.create_score_breakdown_chart(video_data, "my_breakdown.png")

# Trend-Analyse
visualizer.create_trend_analysis(30, "my_trends.png")

# Korrelations-Heatmap
visualizer.create_heatmap("my_heatmap.png")
```

## 🔧 Erweiterte Scoring-Komponenten

### Neue Score-Komponenten

#### 1. **ANR (Age-Normalized Rate)**
- **Berechnung**: Views pro Stunde, normalisiert nach Alter und Follower-Klasse
- **Gewichtung**: 50% (Standard)
- **Beschreibung**: Berücksichtigt das Alter des Videos und die Follower-Größe

#### 2. **CBR (Creator Baseline Ratio)**
- **Berechnung**: Performance relativ zur Creator-Historie
- **Gewichtung**: 30% (Standard)
- **Beschreibung**: Vergleicht mit vorherigen Videos des gleichen Creators

#### 3. **Engagement Rate**
- **Berechnung**: (Likes + Comments + Shares) / Views * 100
- **Gewichtung**: 20% (Standard)
- **Beschreibung**: Misst die Interaktion der Zuschauer

### Engagement-Scoring Details

```python
def engagement_score(views, likes, comments, shares):
    """Berechnet Engagement-Score"""
    if views <= 0:
        return 0.0
    
    engagement_rate = (likes + comments + shares) / views
    normalized_score = min(engagement_rate * 100, 10.0)
    return normalized_score
```

## 📈 Performance-Monitoring

### ML-Metriken

- **R²-Score**: Maß für Modellgüte (0-1, höher ist besser)
- **MSE**: Mean Squared Error (niedriger ist besser)
- **Feature Importance**: Relative Wichtigkeit der Features
- **Korrelationen**: Beziehungen zwischen Score-Komponenten

### Visualisierungs-Metriken

- **Score-Verteilung**: Histogramm der Z-Star Scores
- **Trend-Analyse**: Entwicklung über Zeit
- **Engagement-Raten**: Likes/Comments/Shares Verteilung
- **Performance-Ranking**: Sortierte Video-Liste

## 🛠️ Erweiterte Konfiguration

### ML-Optimierung anpassen

```python
# Erweiterte ML-Konfiguration
optimizer = MLScoringOptimizer("tiktok_scraper.db")

# Verschiedene Modelltypen testen
models = ["random_forest", "gradient_boosting", "linear", "ridge"]
for model in models:
    results = optimizer.train_model(model)
    print(f"{model}: R²={results['r2_score']:.3f}")

# Optuna mit mehr Trials
optuna_results = optimizer.optimize_weights_with_optuna(n_trials=500)
```

### Visualisierung anpassen

```python
# Erweiterte Visualisierung
visualizer = ScoreVisualizer("tiktok_scraper.db")

# Custom Trend-Analyse
visualizer.create_trend_analysis(lookback_days=60, save_path="long_term_trends.png")

# Video-Vergleich
video_ids = ["123456", "789012", "345678"]
visualizer.create_comparison_chart(video_ids, "video_comparison.png")
```

## 🔍 Troubleshooting

### Häufige Probleme

1. **ML-Module nicht verfügbar**
   ```bash
   pip install scikit-learn optuna pandas
   ```

2. **Visualisierungs-Module nicht verfügbar**
   ```bash
   pip install matplotlib seaborn
   ```

3. **Zu wenig Trainingsdaten**
   - Mindestens 50 Videos mit vollständigen Daten erforderlich
   - Sammeln Sie mehr Daten durch Scraping

4. **Fehler bei Visualisierung**
   - Stellen Sie sicher, dass die Datenbank existiert
   - Überprüfen Sie die Dateiberechtigungen für Speicherung

### Debugging

```python
# Debug-Modus aktivieren
import logging
logging.basicConfig(level=logging.DEBUG)

# ML-Optimizer Debug
optimizer = MLScoringOptimizer("tiktok_scraper.db")
X, y = optimizer.load_training_data()
print(f"Trainingsdaten: {len(X)} Samples, {len(X[0])} Features")

# Visualizer Debug
visualizer = ScoreVisualizer("tiktok_scraper.db")
# Teste mit minimalen Daten
```

## 📚 Weiterführende Informationen

### Machine Learning Konzepte

- **Feature Importance**: Relative Wichtigkeit von Eingabevariablen
- **Cross-Validation**: Robuste Modellbewertung
- **Hyperparameter-Optimierung**: Automatische Parameter-Anpassung
- **Ensemble-Methoden**: Kombination mehrerer Modelle

### Visualisierung-Konzepte

- **Radar-Charts**: Mehrdimensionale Datenvergleiche
- **Heatmaps**: Korrelationsmatrizen
- **Trend-Analyse**: Zeitreihen-Visualisierung
- **Scatter-Plots**: Beziehungen zwischen Variablen

### Best Practices

1. **Regelmäßige ML-Optimierung**: Wöchentliche Gewichtungsanpassung
2. **Datenqualität**: Vollständige und saubere Daten
3. **Visualisierung-Export**: Speichern wichtiger Charts
4. **Performance-Monitoring**: Kontinuierliche Überwachung der Scores

## 🎯 Nächste Schritte

1. **Installieren Sie die neuen Abhängigkeiten**
2. **Testen Sie die ML-Optimierung** mit vorhandenen Daten
3. **Erstellen Sie erste Visualisierungen** für Ihre Videos
4. **Passen Sie die Gewichtungen** basierend auf den Ergebnissen an
5. **Überwachen Sie die Performance** über Zeit

Die neuen Features bieten eine professionelle Grundlage für datengetriebene Entscheidungen bei der Video-Auswahl und Scoring-Optimierung.
