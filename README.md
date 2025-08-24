# TikTok Scraper - Test Suite

Diese Test-Suite überprüft alle Komponenten der TikTok Scraper Anwendung auf Logik und Ausführung.

## 📁 Test-Struktur

```
tests/
├── __init__.py                           # Python-Paket-Initialisierung
├── test_scoring_minimal.py               # Tests für Scoring-System
├── test_batch_processor.py               # Tests für Batch-Verarbeitung
├── test_parallel_downloader.py           # Tests für parallele Downloads
├── test_scheduler.py                     # Tests für Scheduling-System
├── test_ml_scoring_optimizer.py          # Tests für ML-Optimierung
├── test_score_visualization.py           # Tests für Score-Visualisierung
├── test_analyze_metadata.py              # Tests für Metadaten-Analyse
├── test_integration.py                   # Integration-Tests
└── README.md                             # Diese Datei
```

## 🧪 Test-Kategorien

### 1. Unit Tests
- **test_scoring_minimal.py**: Testet das Scoring-System
  - Datenbank-Initialisierung
  - ISO-Datums-Parsing
  - Score-Berechnungen
  - Referenz-Statistiken
  - Performance-Tests

- **test_batch_processor.py**: Testet Batch-Verarbeitung
  - Konfigurations-Validierung
  - Video-Abruf
  - Batch-Ausführung
  - Progress-Tracking
  - Fehlerbehandlung

- **test_parallel_downloader.py**: Testet parallele Downloads
  - Download-Task-Erstellung
  - YT-DLP-Integration
  - Metadaten-Speicherung
  - Performance-Monitoring
  - URL-Validierung

- **test_scheduler.py**: Testet Scheduling-System
  - Job-Planung (täglich, wöchentlich, benutzerdefiniert)
  - E-Mail-Benachrichtigungen
  - Logging-System
  - Konfigurations-Validierung

- **test_ml_scoring_optimizer.py**: Testet ML-Optimierung
  - Datenladen und -vorverarbeitung
  - Modell-Training
  - Hyperparameter-Tuning
  - Gewichtungs-Optimierung
  - Modell-Persistierung

- **test_score_visualization.py**: Testet Visualisierung
  - Chart-Erstellung
  - Statistiken-Berechnung
  - Performance-Metriken
  - Export-Funktionen

- **test_analyze_metadata.py**: Testet Metadaten-Analyse
  - Metadaten-Laden
  - Score-Berechnung
  - Creator-Statistiken
  - Engagement-Analyse

### 2. Integration Tests
- **test_integration.py**: Testet Komponenten-Interaktion
  - Scoring → Batch-Processing
  - Batch-Processing → Downloader
  - Scheduler → Batch-Processing
  - ML-Optimizer → Scoring
  - Visualisierung → Scoring
  - Kompletter Workflow
  - Fehlerfortpflanzung
  - Datenkonsistenz

## 🚀 Tests ausführen

### Alle Tests ausführen
```bash
python run_tests.py
```

### Spezifische Tests ausführen
```bash
# Nur Scoring-Tests
python run_tests.py tests.test_scoring_minimal

# Nur Batch-Processing-Tests
python run_tests.py tests.test_batch_processor

# Nur Integration-Tests
python run_tests.py tests.test_integration
```

### Einzelne Test-Klassen ausführen
```bash
# Spezifische Test-Klasse
python -m unittest tests.test_scoring_minimal.TestScoringMinimal

# Spezifische Test-Methode
python -m unittest tests.test_scoring_minimal.TestScoringMinimal.test_score_item
```

### Mit Coverage-Report
```bash
# Installiere coverage (falls nicht vorhanden)
pip install coverage

# Führe Tests mit Coverage aus
coverage run run_tests.py
coverage report
coverage html  # Erstellt HTML-Report
```

## 📊 Test-Berichte

Der Test-Runner erstellt automatisch:

1. **JSON-Bericht**: `test_report_YYYYMMDD_HHMMSS.json`
   - Detaillierte Test-Ergebnisse
   - Performance-Metriken
   - Fehler-Details

2. **HTML-Bericht**: `test_report_YYYYMMDD_HHMMSS.html`
   - Visueller Bericht mit Grafiken
   - Erfolgsraten
   - Test-Suite-Übersicht

## 🔧 Test-Konfiguration

### Umgebungsvariablen
```bash
# Für Tests mit echten API-Calls (optional)
export TIKTOK_API_TOKEN="your_test_token"

# Für Performance-Tests
export TEST_PERFORMANCE=true
```

### Test-Datenbank
- Tests verwenden temporäre SQLite-Datenbanken
- Automatische Bereinigung nach Test-Ausführung
- Isolierte Test-Umgebung

### Mock-Objekte
- Externe APIs werden gemockt
- Datei-System-Operationen werden simuliert
- Netzwerk-Calls werden ersetzt

## 📈 Test-Metriken

### Performance-Anforderungen
- **Unit Tests**: < 1 Sekunde pro Test
- **Integration Tests**: < 5 Sekunden pro Test
- **Gesamte Test-Suite**: < 30 Sekunden

### Coverage-Ziele
- **Code Coverage**: > 90%
- **Branch Coverage**: > 85%
- **Function Coverage**: > 95%

## 🐛 Fehlerbehandlung

### Häufige Fehler
1. **Import-Fehler**: Stellen Sie sicher, dass alle Abhängigkeiten installiert sind
2. **Datenbank-Fehler**: Tests verwenden temporäre Datenbanken
3. **Permission-Fehler**: Stellen Sie sicher, dass Schreibrechte vorhanden sind

### Debug-Modus
```bash
# Detaillierte Ausgabe
python run_tests.py --verbose

# Nur fehlgeschlagene Tests
python run_tests.py --failfast
```

## 🔄 Continuous Integration

### GitHub Actions
```yaml
name: Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Set up Python
        uses: actions/setup-python@v2
        with:
          python-version: 3.9
      - name: Install dependencies
        run: pip install -r requirements.txt
      - name: Run tests
        run: python run_tests.py
```

### Pre-commit Hooks
```bash
# Installiere pre-commit
pip install pre-commit

# Konfiguriere Hooks
pre-commit install
```

## 📝 Test-Schreiben

### Neue Tests hinzufügen
1. Erstelle neue Test-Datei: `tests/test_new_component.py`
2. Erbe von `unittest.TestCase`
3. Implementiere `setUp()` und `tearDown()` Methoden
4. Schreibe Test-Methoden mit `test_` Prefix

### Beispiel-Test
```python
import unittest
from unittest.mock import patch, Mock

class TestNewComponent(unittest.TestCase):
    def setUp(self):
        """Setup für jeden Test"""
        self.component = NewComponent()
    
    def test_basic_functionality(self):
        """Testet grundlegende Funktionalität"""
        result = self.component.do_something()
        self.assertIsNotNone(result)
        self.assertEqual(result, expected_value)
    
    @patch('external_library.function')
    def test_with_mock(self, mock_function):
        """Testet mit Mock-Objekt"""
        mock_function.return_value = "mocked_result"
        result = self.component.call_external()
        self.assertEqual(result, "mocked_result")
```

## 🎯 Best Practices

### Test-Design
- **AAA-Pattern**: Arrange, Act, Assert
- **Isolation**: Jeder Test ist unabhängig
- **Descriptive Names**: Aussagekräftige Test-Namen
- **Single Responsibility**: Ein Test, eine Funktionalität

### Mock-Strategien
- Mock externe Abhängigkeiten
- Verwende `unittest.mock.patch`
- Teste Edge Cases
- Simuliere Fehler-Szenarien

### Daten-Management
- Verwende temporäre Dateien
- Bereinige nach Tests
- Verwende Test-Fixtures
- Isoliere Test-Daten

## 📚 Weitere Ressourcen

- [Python unittest Dokumentation](https://docs.python.org/3/library/unittest.html)
- [unittest.mock Dokumentation](https://docs.python.org/3/library/unittest.mock.html)
- [Test-Driven Development](https://en.wikipedia.org/wiki/Test-driven_development)
- [Continuous Integration Best Practices](https://martinfowler.com/articles/continuousIntegration.html)
