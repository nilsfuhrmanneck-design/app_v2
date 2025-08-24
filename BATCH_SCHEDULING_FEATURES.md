# 🔄 Batch-Processing & 📅 Scheduling Features

## Übersicht

Das TikTok Scraper System wurde um zwei wichtige Automatisierungs-Features erweitert:

1. **Batch-Processing**: Automatische Verarbeitung großer Video-Mengen
2. **Scheduling**: Zeitgesteuerte, automatische Scraping-Sessions

## 🚀 Installation der neuen Features

### Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

Die neuen Abhängigkeiten umfassen:
- `schedule>=1.2.0` - Für zeitgesteuerte Ausführung

## 🔄 Batch-Processing

### Übersicht

Batch-Processing führt automatisch den kompletten Workflow durch:
1. **Scraping**: Sammelt Videos von konfigurierten Quellen
2. **Scoring**: Berechnet Scores für alle Videos
3. **Download**: Lädt die besten Videos parallel herunter

### GUI-Konfiguration

#### Score-Schwellen (konfigurierbar)
- **Min. Score-Schwelle**: Mindest-Score für Download (Standard: 2.0)
- **Max. Videos Download**: Maximale Anzahl Downloads (Standard: 50)

#### Batch-Start
1. Konfigurieren Sie Ihre Quellen (Hashtags, Creator, Suche)
2. Setzen Sie die Score-Schwellen
3. Klicken Sie auf "🚀 Batch starten"

### Verwendung in der GUI

#### 1. **Batch starten**
- Klicken Sie auf "🚀 Batch starten"
- Der Batch läuft automatisch durch alle Phasen
- Fortschritt wird in Echtzeit angezeigt

#### 2. **Batch stoppen**
- Klicken Sie auf "⏹️ Batch stoppen"
- Laufende Downloads werden sauber beendet

#### 3. **Status-Überwachung**
- Progress-Bar zeigt aktuellen Fortschritt
- Status-Label zeigt aktuelle Phase
- Log-Nachrichten zeigen Details

### Batch-Phasen

#### Phase 1: Scraping (10-30%)
- Sammelt Videos von allen konfigurierten Quellen
- Speichert Metadaten in der Datenbank
- Zeigt Anzahl gefundener Videos

#### Phase 2: Scoring (30-70%)
- Berechnet Scores für alle neuen Videos
- Verwendet ANR, CBR und Engagement-Komponenten
- Zeigt Anzahl gescorter Videos

#### Phase 3: Download (70-100%)
- Lädt Videos mit hohen Scores parallel herunter
- Verwendet konfigurierte Schwellen
- Zeigt Download-Fortschritt

### Konfiguration

```python
# Beispiel: Batch-Konfiguration
config = BatchConfig(
    api_token="your_token",
    hashtags=["viral", "funny"],
    creators=["nba"],
    search_terms=["street workout"],
    raw_pool_size=100,
    target_downloads=20,
    min_score_threshold=2.5,  # GUI-konfigurierbar
    max_videos_to_download=50,  # GUI-konfigurierbar
    max_workers=4,
    max_concurrent=8
)
```

## 📅 Automatisches Scheduling

### Übersicht

Scheduling ermöglicht zeitgesteuerte, automatische Batch-Ausführung:
- **Täglich**: Einmal pro Tag zur festgelegten Zeit
- **Wöchentlich**: An bestimmten Wochentagen
- **Benutzerdefiniert**: In regelmäßigen Intervallen

### GUI-Konfiguration

#### Schedule-Einstellungen
- **Schedule-Typ**: Täglich/Wöchentlich/Benutzerdefiniert
- **Zeit**: Uhrzeit für Ausführung (Standard: 02:00)
- **Job-ID**: Eindeutige Bezeichnung für den Job

#### Scheduler-Steuerung
- **Job hinzufügen**: Erstellt neuen geplanten Job
- **Scheduler starten**: Startet den Scheduler-Service
- **Scheduler stoppen**: Stoppt alle geplanten Jobs

### Verwendung in der GUI

#### 1. **Job konfigurieren**
- Wählen Sie Schedule-Typ
- Setzen Sie Ausführungszeit
- Geben Sie Job-ID ein

#### 2. **Job hinzufügen**
- Klicken Sie auf "📅 Job hinzufügen"
- Job wird in Datenbank gespeichert
- Konfiguration wird validiert

#### 3. **Scheduler starten**
- Klicken Sie auf "▶️ Scheduler starten"
- Scheduler läuft im Hintergrund
- Jobs werden automatisch ausgeführt

#### 4. **Scheduler stoppen**
- Klicken Sie auf "⏹️ Scheduler stoppen"
- Alle Jobs werden gestoppt
- Scheduler wird beendet

### Schedule-Typen

#### Täglich
```python
# Führt Batch täglich um 02:00 Uhr aus
schedule_config = ScheduleConfig(
    schedule_type='daily',
    time='02:00',
    batch_config=batch_config
)
```

#### Wöchentlich
```python
# Führt Batch montags und donnerstags um 14:00 Uhr aus
schedule_config = ScheduleConfig(
    schedule_type='weekly',
    time='14:00',
    days=['monday', 'thursday'],
    batch_config=batch_config
)
```

#### Benutzerdefiniert
```python
# Führt Batch alle 6 Stunden aus
schedule_config = ScheduleConfig(
    schedule_type='custom',
    interval_hours=6,
    batch_config=batch_config
)
```

### Automatische Features

#### E-Mail-Benachrichtigungen
- Automatische Reports nach Batch-Ausführung
- Erfolgs-/Fehler-Benachrichtigungen
- Detaillierte Statistiken

#### Datenbereinigung
- Automatisches Löschen alter Daten
- Konfigurierbare Aufbewahrungszeit
- Speicherplatz-Optimierung

## 🔧 Erweiterte Konfiguration

### Batch-Processing anpassen

```python
# Erweiterte Batch-Konfiguration
config = BatchConfig(
    api_token="your_token",
    hashtags=["viral", "funny", "trending"],
    creators=["nba", "natgeo"],
    search_terms=["street workout", "dance"],
    raw_pool_size=200,
    target_downloads=50,
    min_score_threshold=3.0,  # Höhere Qualität
    max_videos_to_download=100,
    max_workers=8,  # Mehr parallele Downloads
    max_concurrent=16,
    auto_retry_failed=True,
    max_retries=3,
    save_metadata=True
)
```

### Scheduling anpassen

```python
# Erweiterte Schedule-Konfiguration
schedule_config = ScheduleConfig(
    schedule_type='daily',
    time='03:00',  # 3 Uhr morgens
    batch_config=batch_config,
    email_notifications=True,
    email_recipients=['user@example.com'],
    smtp_server='smtp.gmail.com',
    smtp_port=587,
    smtp_username='your_email@gmail.com',
    smtp_password='your_app_password',
    auto_cleanup=True,
    cleanup_days=30
)
```

## 📊 Monitoring & Statistiken

### Batch-Statistiken
- Gesamtanzahl Batches
- Erfolgreiche/fehlgeschlagene Batches
- Anzahl gescrapte Videos
- Anzahl heruntergeladene Videos

### Scheduler-Statistiken
- Laufzeit des Schedulers
- Anzahl geplanter Jobs
- Letzte Ausführung
- Nächste geplante Ausführung

### Datenbank-Tabellen
```sql
-- Batch-Reports
CREATE TABLE batch_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT,
    report_data TEXT,
    success BOOLEAN
);

-- Scheduled Jobs
CREATE TABLE scheduled_jobs (
    job_id TEXT PRIMARY KEY,
    config_data TEXT,
    created_at TEXT
);
```

## 🛠️ Troubleshooting

### Häufige Probleme

#### 1. **Batch startet nicht**
- Überprüfen Sie API Token
- Stellen Sie sicher, dass Quellen konfiguriert sind
- Prüfen Sie Score-Schwellen

#### 2. **Scheduler läuft nicht**
- Überprüfen Sie Job-Konfiguration
- Stellen Sie sicher, dass Scheduler gestartet ist
- Prüfen Sie Datenbank-Verbindung

#### 3. **Downloads schlagen fehl**
- Überprüfen Sie Internet-Verbindung
- Stellen Sie sicher, dass Downloads-Ordner existiert
- Prüfen Sie yt-dlp Installation

### Debugging

```python
# Debug-Modus aktivieren
import logging
logging.basicConfig(level=logging.DEBUG)

# Batch-Processor Debug
processor = BatchProcessor()
config = BatchConfig(...)
result = processor.run_complete_batch(config)
print(f"Batch-Ergebnis: {result}")

# Scheduler Debug
scheduler = Scheduler()
status = scheduler.get_scheduler_status()
print(f"Scheduler-Status: {status}")
```

## 📚 Best Practices

### 1. **Score-Schwellen optimieren**
- Starten Sie mit moderaten Schwellen (2.0-3.0)
- Passen Sie basierend auf Ergebnissen an
- Überwachen Sie Download-Qualität

### 2. **Scheduling-Zeiten wählen**
- Wählen Sie Zeiten mit wenig Traffic (nachts)
- Berücksichtigen Sie API-Limits
- Planen Sie Wartungszeiten ein

### 3. **Ressourcen-Management**
- Begrenzen Sie parallele Downloads
- Überwachen Sie Speicherplatz
- Führen Sie regelmäßige Bereinigung durch

### 4. **Monitoring**
- Überprüfen Sie Batch-Reports regelmäßig
- Überwachen Sie Scheduler-Status
- Reagieren Sie auf Fehler schnell

## 🎯 Nächste Schritte

1. **Installieren Sie die neuen Abhängigkeiten**
2. **Konfigurieren Sie Score-Schwellen** in der GUI
3. **Testen Sie Batch-Processing** mit kleinen Mengen
4. **Erstellen Sie erste geplante Jobs**
5. **Überwachen Sie die Ergebnisse** und optimieren Sie

Die neuen Features bieten eine vollständige Automatisierung des TikTok-Scraping-Workflows mit konfigurierbaren Schwellen und zeitgesteuerter Ausführung.
