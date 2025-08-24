#!/usr/bin/env python3
"""
Test Runner für die TikTok Scraper Anwendung
Führt alle Tests aus und erstellt detaillierte Berichte
"""

import unittest
import sys
import os
import time
import json
from datetime import datetime
from pathlib import Path

# Füge src zum Python-Pfad hinzu
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def run_all_tests():
    """Führt alle Tests aus und erstellt Berichte"""
    
    print("🧪 TikTok Scraper - Test Suite")
    print("=" * 50)
    print(f"Startzeit: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Sammle alle Test-Dateien
    test_files = [
        'tests.test_scoring_minimal',
        'tests.test_batch_processor',
        'tests.test_parallel_downloader',
        'tests.test_scheduler',
        'tests.test_ml_scoring_optimizer',
        'tests.test_score_visualization',
        'tests.test_analyze_metadata',
        'tests.test_integration'
    ]
    
    # Test-Ergebnisse
    results = {
        'start_time': datetime.now().isoformat(),
        'test_suites': {},
        'summary': {
            'total_tests': 0,
            'passed': 0,
            'failed': 0,
            'errors': 0,
            'skipped': 0
        }
    }
    
    # Führe Tests aus
    for test_file in test_files:
        print(f"📋 Führe Tests aus: {test_file}")
        print("-" * 40)
        
        try:
            # Lade Test-Suite
            loader = unittest.TestLoader()
            suite = loader.loadTestsFromName(test_file)
            
            # Führe Tests aus
            runner = unittest.TextTestRunner(verbosity=2, stream=sys.stdout)
            start_time = time.time()
            test_result = runner.run(suite)
            end_time = time.time()
            
            # Sammle Ergebnisse
            suite_results = {
                'tests_run': test_result.testsRun,
                'failures': len(test_result.failures),
                'errors': len(test_result.errors),
                'skipped': len(getattr(test_result, 'skipped', [])),
                'execution_time': end_time - start_time,
                'success': test_result.wasSuccessful()
            }
            
            results['test_suites'][test_file] = suite_results
            
            # Update Summary
            results['summary']['total_tests'] += test_result.testsRun
            results['summary']['failed'] += len(test_result.failures)
            results['summary']['errors'] += len(test_result.errors)
            results['summary']['skipped'] += len(getattr(test_result, 'skipped', []))
            
            # Zeige Ergebnisse
            print(f"✅ Tests ausgeführt: {test_result.testsRun}")
            print(f"❌ Fehler: {len(test_result.failures)}")
            print(f"⚠️  Fehler: {len(test_result.errors)}")
            print(f"⏭️  Übersprungen: {len(getattr(test_result, 'skipped', []))}")
            print(f"⏱️  Ausführungszeit: {end_time - start_time:.2f}s")
            print(f"🎯 Status: {'✅ Erfolgreich' if test_result.wasSuccessful() else '❌ Fehler'}")
            print()
            
            # Zeige Details bei Fehlern
            if test_result.failures:
                print("❌ Fehler Details:")
                for test, traceback in test_result.failures:
                    print(f"  - {test}: {traceback.split('AssertionError:')[-1].strip()}")
                print()
            
            if test_result.errors:
                print("⚠️  Fehler Details:")
                for test, traceback in test_result.errors:
                    print(f"  - {test}: {traceback.split('Exception:')[-1].strip()}")
                print()
                
        except Exception as e:
            print(f"❌ Fehler beim Laden der Tests: {e}")
            print()
            
            results['test_suites'][test_file] = {
                'error': str(e),
                'tests_run': 0,
                'failures': 0,
                'errors': 1,
                'skipped': 0,
                'execution_time': 0,
                'success': False
            }
            
            results['summary']['errors'] += 1
    
    # Berechne Erfolgsrate
    total_tests = results['summary']['total_tests']
    if total_tests > 0:
        results['summary']['passed'] = total_tests - results['summary']['failed'] - results['summary']['errors'] - results['summary']['skipped']
        results['summary']['success_rate'] = (results['summary']['passed'] / total_tests) * 100
    else:
        results['summary']['success_rate'] = 0
    
    results['end_time'] = datetime.now().isoformat()
    results['total_execution_time'] = time.time() - time.mktime(datetime.fromisoformat(results['start_time']).timetuple())
    
    # Zeige Zusammenfassung
    print("📊 TEST ZUSAMMENFASSUNG")
    print("=" * 50)
    print(f"Gesamte Tests: {results['summary']['total_tests']}")
    print(f"✅ Bestanden: {results['summary']['passed']}")
    print(f"❌ Fehler: {results['summary']['failed']}")
    print(f"⚠️  Fehler: {results['summary']['errors']}")
    print(f"⏭️  Übersprungen: {results['summary']['skipped']}")
    print(f"📈 Erfolgsrate: {results['summary']['success_rate']:.1f}%")
    print(f"⏱️  Gesamtzeit: {results['total_execution_time']:.2f}s")
    print()
    
    # Zeige Test-Suite Details
    print("📋 TEST-SUITE DETAILS")
    print("=" * 50)
    for suite_name, suite_result in results['test_suites'].items():
        if 'error' in suite_result:
            print(f"❌ {suite_name}: Fehler beim Laden")
        else:
            status = "✅" if suite_result['success'] else "❌"
            print(f"{status} {suite_name}: {suite_result['tests_run']} Tests, "
                  f"{suite_result['execution_time']:.2f}s, "
                  f"{suite_result['failures']} Fehler, {suite_result['errors']} Fehler")
    print()
    
    # Speichere Bericht
    report_file = f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"📄 Detaillierter Bericht gespeichert: {report_file}")
    
    # Erstelle HTML-Bericht
    create_html_report(results, report_file.replace('.json', '.html'))
    
    # Return Code basierend auf Erfolg
    if results['summary']['failed'] > 0 or results['summary']['errors'] > 0:
        print("❌ Tests fehlgeschlagen!")
        return 1
    else:
        print("✅ Alle Tests erfolgreich!")
        return 0

def create_html_report(results, filename):
    """Erstellt einen HTML-Bericht"""
    
    html_content = f"""
<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TikTok Scraper - Test Bericht</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background-color: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            text-align: center;
            margin-bottom: 30px;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .summary-card {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 10px;
            text-align: center;
        }}
        .summary-card h3 {{
            margin: 0 0 10px 0;
            font-size: 2em;
        }}
        .summary-card p {{
            margin: 0;
            opacity: 0.9;
        }}
        .success {{ background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); }}
        .error {{ background: linear-gradient(135deg, #fa709a 0%, #fee140 100%); }}
        .warning {{ background: linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%); color: #333; }}
        .suite-details {{
            margin-top: 30px;
        }}
        .suite-card {{
            background-color: #f8f9fa;
            border: 1px solid #dee2e6;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 15px;
        }}
        .suite-card h3 {{
            margin: 0 0 15px 0;
            color: #333;
        }}
        .suite-stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
        }}
        .stat {{
            text-align: center;
            padding: 10px;
            background-color: white;
            border-radius: 5px;
            border: 1px solid #dee2e6;
        }}
        .stat-value {{
            font-size: 1.5em;
            font-weight: bold;
            color: #007bff;
        }}
        .stat-label {{
            font-size: 0.9em;
            color: #6c757d;
        }}
        .timestamp {{
            text-align: center;
            color: #6c757d;
            margin-top: 30px;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🧪 TikTok Scraper - Test Bericht</h1>
        
        <div class="summary">
            <div class="summary-card success">
                <h3>{results['summary']['passed']}</h3>
                <p>Bestanden</p>
            </div>
            <div class="summary-card error">
                <h3>{results['summary']['failed']}</h3>
                <p>Fehler</p>
            </div>
            <div class="summary-card warning">
                <h3>{results['summary']['errors']}</h3>
                <p>Fehler</p>
            </div>
            <div class="summary-card">
                <h3>{results['summary']['success_rate']:.1f}%</h3>
                <p>Erfolgsrate</p>
            </div>
        </div>
        
        <div class="suite-details">
            <h2>Test-Suite Details</h2>
"""
    
    for suite_name, suite_result in results['test_suites'].items():
        if 'error' in suite_result:
            html_content += f"""
            <div class="suite-card">
                <h3>❌ {suite_name}</h3>
                <p><strong>Fehler:</strong> {suite_result['error']}</p>
            </div>
"""
        else:
            status_icon = "✅" if suite_result['success'] else "❌"
            html_content += f"""
            <div class="suite-card">
                <h3>{status_icon} {suite_name}</h3>
                <div class="suite-stats">
                    <div class="stat">
                        <div class="stat-value">{suite_result['tests_run']}</div>
                        <div class="stat-label">Tests</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">{suite_result['execution_time']:.2f}s</div>
                        <div class="stat-label">Zeit</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">{suite_result['failures']}</div>
                        <div class="stat-label">Fehler</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value">{suite_result['errors']}</div>
                        <div class="stat-label">Fehler</div>
                    </div>
                </div>
            </div>
"""
    
    html_content += f"""
        </div>
        
        <div class="timestamp">
            <p>Bericht erstellt am: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p>Gesamtausführungszeit: {results['total_execution_time']:.2f} Sekunden</p>
        </div>
    </div>
</body>
</html>
"""
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"🌐 HTML-Bericht erstellt: {filename}")

def run_specific_tests(test_pattern):
    """Führt spezifische Tests aus"""
    print(f"🧪 Führe Tests aus: {test_pattern}")
    print("=" * 50)
    
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromName(test_pattern)
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return 0 if result.wasSuccessful() else 1

def main():
    """Hauptfunktion"""
    if len(sys.argv) > 1:
        # Spezifische Tests ausführen
        test_pattern = sys.argv[1]
        return run_specific_tests(test_pattern)
    else:
        # Alle Tests ausführen
        return run_all_tests()

if __name__ == '__main__':
    sys.exit(main())
