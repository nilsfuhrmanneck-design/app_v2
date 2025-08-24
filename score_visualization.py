#!/usr/bin/env python3
"""
Score Visualization Module
Grafische Darstellung der Score-Komponenten und Performance-Analysen
"""

import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import sqlite3
import json
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
import seaborn as sns
from pathlib import Path

# Setze Matplotlib-Style für bessere Visualisierungen
plt.style.use('seaborn-v0_8')
sns.set_palette("husl")

class ScoreVisualizer:
    """Visualisiert Score-Komponenten und Performance-Metriken"""
    
    def __init__(self, db_path: str = "tiktok_scraper.db"):
        self.db_path = db_path
        self.output_dir = Path("score_visualizations")
        self.output_dir.mkdir(exist_ok=True)
        
    def create_score_breakdown_chart(self, video_data: Dict[str, any], 
                                   save_path: Optional[str] = None) -> str:
        """Erstellt ein detailliertes Score-Breakdown Chart"""
        
        # Extrahiere Score-Komponenten
        components = video_data.get("components", {})
        
        if not components:
            return "Keine Score-Komponenten verfügbar"
        
        # Erstelle Figure mit Subplots
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('🎯 Detaillierte Score-Analyse', fontsize=16, fontweight='bold')
        
        # 1. Radar Chart für Score-Komponenten
        self._create_radar_chart(ax1, components)
        
        # 2. Balkendiagramm für Gewichtungen
        self._create_weight_bar_chart(ax2, components)
        
        # 3. Performance-Metriken
        self._create_performance_metrics(ax3, video_data)
        
        # 4. Engagement-Details
        self._create_engagement_details(ax4, video_data)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            return f"Chart gespeichert: {save_path}"
        
        plt.show()
        return "Chart angezeigt"
    
    def _create_radar_chart(self, ax, components: Dict[str, any]):
        """Erstellt ein Radar-Chart für Score-Komponenten"""
        categories = list(components.keys())
        values = [components[cat]["value"] for cat in categories]
        weights = [components[cat]["weight"] for cat in categories]
        
        # Normalisiere Werte für Radar-Chart (0-1)
        max_val = max(abs(v) for v in values) if values else 1
        normalized_values = [v / max_val if max_val > 0 else 0 for v in values]
        
        # Anzahl Kategorien
        N = len(categories)
        angles = [n / float(N) * 2 * np.pi for n in range(N)]
        angles += angles[:1]  # Schließe den Kreis
        
        # Werte für Plot
        values_plot = normalized_values + normalized_values[:1]
        weights_plot = weights + weights[:1]
        
        # Radar-Chart
        ax.plot(angles, values_plot, 'o-', linewidth=2, label='Score-Werte', color='#2E86AB')
        ax.fill(angles, values_plot, alpha=0.25, color='#2E86AB')
        
        # Gewichtungen als zweite Linie
        ax.plot(angles, weights_plot, 's-', linewidth=2, label='Gewichtungen', color='#A23B72')
        ax.fill(angles, weights_plot, alpha=0.25, color='#A23B72')
        
        # Labels
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels([comp.replace('_', ' ').title() for comp in categories])
        ax.set_ylim(0, 1)
        ax.set_title('📊 Score-Komponenten Radar', fontweight='bold')
        ax.legend()
        ax.grid(True)
    
    def _create_weight_bar_chart(self, ax, components: Dict[str, any]):
        """Erstellt ein Balkendiagramm für Gewichtungen"""
        categories = list(components.keys())
        weights = [components[cat]["weight"] for cat in categories]
        values = [components[cat]["value"] for cat in categories]
        
        # Farben basierend auf Werten
        colors = ['#2E86AB' if v >= 0 else '#A23B72' for v in values]
        
        bars = ax.bar(categories, weights, color=colors, alpha=0.7)
        ax.set_title('⚖️ Score-Gewichtungen', fontweight='bold')
        ax.set_ylabel('Gewichtung')
        ax.set_ylim(0, max(weights) * 1.2)
        
        # Werte auf Balken anzeigen
        for bar, weight, value in zip(bars, weights, values):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + 0.01,
                   f'{weight:.2f}\n({value:+.2f})', ha='center', va='bottom', fontsize=9)
        
        # X-Achse Labels rotieren
        ax.tick_params(axis='x', rotation=45)
    
    def _create_performance_metrics(self, ax, video_data: Dict[str, any]):
        """Erstellt Performance-Metriken Visualisierung"""
        raw_scores = video_data.get("raw_scores", {})
        metadata = video_data.get("metadata", {})
        
        # Metriken sammeln
        metrics = {
            'Views': metadata.get('views', 0),
            'Views/Stunde': raw_scores.get('views_per_hour', 0),
            'Engagement %': raw_scores.get('engagement_rate', 0) * 100,
            'Gesamt-Score': raw_scores.get('total_score', 0)
        }
        
        # Balkendiagramm
        categories = list(metrics.keys())
        values = list(metrics.values())
        
        # Normalisiere für bessere Darstellung
        max_val = max(values) if values else 1
        normalized_values = [v / max_val for v in values]
        
        bars = ax.bar(categories, normalized_values, color=['#2E86AB', '#A23B72', '#F18F01', '#C73E1D'])
        ax.set_title('📈 Performance-Metriken', fontweight='bold')
        ax.set_ylabel('Normalisierte Werte')
        ax.set_ylim(0, 1.2)
        
        # Werte auf Balken anzeigen
        for bar, value, norm_value in zip(bars, values, normalized_values):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + 0.02,
                   f'{value:,.0f}', ha='center', va='bottom', fontsize=9)
        
        ax.tick_params(axis='x', rotation=45)
    
    def _create_engagement_details(self, ax, video_data: Dict[str, any]):
        """Erstellt Engagement-Details Visualisierung"""
        metadata = video_data.get("metadata", {})
        
        likes = metadata.get('likes', 0)
        comments = metadata.get('comments', 0)
        shares = metadata.get('shares', 0)
        views = metadata.get('views', 1)
        
        # Engagement-Raten berechnen
        engagement_data = {
            'Likes': likes / views * 100,
            'Comments': comments / views * 100,
            'Shares': shares / views * 100
        }
        
        # Pie Chart
        labels = list(engagement_data.keys())
        sizes = list(engagement_data.values())
        colors = ['#2E86AB', '#A23B72', '#F18F01']
        
        # Filtere 0-Werte
        non_zero_data = [(label, size, color) for label, size, color in zip(labels, sizes, colors) if size > 0]
        
        if non_zero_data:
            labels, sizes, colors = zip(*non_zero_data)
            ax.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90)
        else:
            ax.text(0.5, 0.5, 'Keine Engagement-Daten', ha='center', va='center', transform=ax.transAxes)
        
        ax.set_title('💬 Engagement-Verteilung', fontweight='bold')
    
    def create_trend_analysis(self, lookback_days: int = 30, save_path: Optional[str] = None):
        """Erstellt Trend-Analyse über Zeit"""
        conn = sqlite3.connect(self.db_path)
        
        # Hole Zeitreihen-Daten
        query = f"""
        SELECT 
            v.create_time, v.score_z_star, v.score_z_anr, v.score_z_cbr,
            v.views, v.likes, v.comments, v.shares
        FROM videos v
        WHERE v.create_time >= datetime('now','-{lookback_days} days')
          AND v.score_z_star IS NOT NULL
        ORDER BY v.create_time ASC
        """
        
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()
        conn.close()
        
        if len(rows) < 10:
            return "Zu wenig Daten für Trend-Analyse"
        
        # Daten vorbereiten
        dates = []
        z_star_scores = []
        z_anr_scores = []
        z_cbr_scores = []
        engagement_rates = []
        
        for row in rows:
            create_time, z_star, z_anr, z_cbr, views, likes, comments, shares = row
            
            try:
                dt = datetime.fromisoformat(create_time.replace('Z', '+00:00'))
                dates.append(dt)
                z_star_scores.append(z_star or 0)
                z_anr_scores.append(z_anr or 0)
                z_cbr_scores.append(z_cbr or 0)
                
                # Engagement Rate
                engagement_rate = (likes + comments + shares) / max(views, 1) * 100
                engagement_rates.append(engagement_rate)
            except:
                continue
        
        # Erstelle Figure
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle(f'📈 Score-Trends (letzte {lookback_days} Tage)', fontsize=16, fontweight='bold')
        
        # 1. Gesamt-Score Trend
        ax1.plot(dates, z_star_scores, 'o-', color='#2E86AB', alpha=0.7)
        ax1.set_title('🎯 Gesamt-Score Trend', fontweight='bold')
        ax1.set_ylabel('Z-Star Score')
        ax1.grid(True, alpha=0.3)
        
        # Trendlinie
        if len(dates) > 5:
            z = np.polyfit(range(len(dates)), z_star_scores, 1)
            p = np.poly1d(z)
            ax1.plot(dates, p(range(len(dates))), "--", color='red', alpha=0.8)
        
        # 2. Score-Komponenten Vergleich
        ax2.plot(dates, z_anr_scores, 'o-', label='ANR', color='#2E86AB', alpha=0.7)
        ax2.plot(dates, z_cbr_scores, 's-', label='CBR', color='#A23B72', alpha=0.7)
        ax2.set_title('📊 Score-Komponenten', fontweight='bold')
        ax2.set_ylabel('Z-Scores')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        # 3. Engagement Rate Trend
        ax3.plot(dates, engagement_rates, 'o-', color='#F18F01', alpha=0.7)
        ax3.set_title('💬 Engagement Rate Trend', fontweight='bold')
        ax3.set_ylabel('Engagement Rate (%)')
        ax3.grid(True, alpha=0.3)
        
        # 4. Score-Verteilung
        ax4.hist(z_star_scores, bins=20, color='#2E86AB', alpha=0.7, edgecolor='black')
        ax4.set_title('📊 Score-Verteilung', fontweight='bold')
        ax4.set_xlabel('Z-Star Score')
        ax4.set_ylabel('Häufigkeit')
        ax4.axvline(np.mean(z_star_scores), color='red', linestyle='--', label=f'Mittelwert: {np.mean(z_star_scores):.2f}')
        ax4.legend()
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            return f"Trend-Analyse gespeichert: {save_path}"
        
        plt.show()
        return "Trend-Analyse angezeigt"
    
    def create_comparison_chart(self, video_ids: List[str], save_path: Optional[str] = None):
        """Erstellt Vergleichschart für mehrere Videos"""
        conn = sqlite3.connect(self.db_path)
        
        # Hole Daten für alle Videos
        placeholders = ','.join(['?' for _ in video_ids])
        query = f"""
        SELECT 
            v.video_id, v.score_z_star, v.score_z_anr, v.score_z_cbr,
            v.views, v.likes, v.comments, v.shares, v.author_username
        FROM videos v
        WHERE v.video_id IN ({placeholders})
        """
        
        cursor = conn.cursor()
        cursor.execute(query, video_ids)
        rows = cursor.fetchall()
        conn.close()
        
        if not rows:
            return "Keine Daten für die angegebenen Video-IDs gefunden"
        
        # Daten vorbereiten
        video_data = {}
        for row in rows:
            video_id, z_star, z_anr, z_cbr, views, likes, comments, shares, author = row
            
            engagement_rate = (likes + comments + shares) / max(views, 1) * 100
            
            video_data[video_id] = {
                'author': author or 'Unbekannt',
                'z_star': z_star or 0,
                'z_anr': z_anr or 0,
                'z_cbr': z_cbr or 0,
                'engagement_rate': engagement_rate,
                'views': views or 0
            }
        
        # Erstelle Vergleichschart
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('🔄 Video-Vergleich', fontsize=16, fontweight='bold')
        
        # Labels für X-Achse
        labels = [f"{data['author'][:15]}..." if len(data['author']) > 15 else data['author'] 
                 for data in video_data.values()]
        
        # 1. Gesamt-Score Vergleich
        z_star_values = [data['z_star'] for data in video_data.values()]
        bars1 = ax1.bar(labels, z_star_values, color='#2E86AB', alpha=0.7)
        ax1.set_title('🎯 Gesamt-Score Vergleich', fontweight='bold')
        ax1.set_ylabel('Z-Star Score')
        ax1.tick_params(axis='x', rotation=45)
        
        # Werte auf Balken
        for bar, value in zip(bars1, z_star_values):
            height = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2., height + 0.01,
                    f'{value:.2f}', ha='center', va='bottom')
        
        # 2. Score-Komponenten Vergleich
        x = np.arange(len(labels))
        width = 0.25
        
        z_anr_values = [data['z_anr'] for data in video_data.values()]
        z_cbr_values = [data['z_cbr'] for data in video_data.values()]
        
        ax2.bar(x - width, z_anr_values, width, label='ANR', color='#2E86AB', alpha=0.7)
        ax2.bar(x, z_cbr_values, width, label='CBR', color='#A23B72', alpha=0.7)
        ax2.bar(x + width, [data['engagement_rate'] for data in video_data.values()], 
                width, label='Engagement', color='#F18F01', alpha=0.7)
        
        ax2.set_title('📊 Score-Komponenten Vergleich', fontweight='bold')
        ax2.set_ylabel('Z-Scores / Engagement Rate')
        ax2.set_xticks(x)
        ax2.set_xticklabels(labels, rotation=45)
        ax2.legend()
        
        # 3. Views vs Engagement
        views_values = [data['views'] for data in video_data.values()]
        engagement_values = [data['engagement_rate'] for data in video_data.values()]
        
        scatter = ax3.scatter(views_values, engagement_values, 
                            s=100, alpha=0.7, c=z_star_values, cmap='viridis')
        ax3.set_title('📈 Views vs Engagement', fontweight='bold')
        ax3.set_xlabel('Views')
        ax3.set_ylabel('Engagement Rate (%)')
        ax3.set_xscale('log')
        
        # Colorbar
        cbar = plt.colorbar(scatter, ax=ax3)
        cbar.set_label('Z-Star Score')
        
        # 4. Performance-Ranking
        sorted_data = sorted(video_data.items(), key=lambda x: x[1]['z_star'], reverse=True)
        sorted_labels = [f"{data['author'][:15]}..." if len(data['author']) > 15 else data['author'] 
                        for _, data in sorted_data]
        sorted_scores = [data['z_star'] for _, data in sorted_data]
        
        bars4 = ax4.barh(sorted_labels, sorted_scores, color='#2E86AB', alpha=0.7)
        ax4.set_title('🏆 Performance-Ranking', fontweight='bold')
        ax4.set_xlabel('Z-Star Score')
        
        # Werte auf Balken
        for bar, value in zip(bars4, sorted_scores):
            width = bar.get_width()
            ax4.text(width + 0.01, bar.get_y() + bar.get_height()/2.,
                    f'{value:.2f}', ha='left', va='center')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            return f"Vergleichschart gespeichert: {save_path}"
        
        plt.show()
        return "Vergleichschart angezeigt"
    
    def create_heatmap(self, save_path: Optional[str] = None):
        """Erstellt Heatmap für Score-Korrelationen"""
        conn = sqlite3.connect(self.db_path)
        
        # Hole alle Score-Daten
        query = """
        SELECT 
            v.score_z_star, v.score_z_anr, v.score_z_cbr,
            v.views, v.likes, v.comments, v.shares, v.followers
        FROM videos v
        WHERE v.score_z_star IS NOT NULL
          AND v.views IS NOT NULL
        LIMIT 1000
        """
        
        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()
        conn.close()
        
        if len(rows) < 50:
            return "Zu wenig Daten für Heatmap"
        
        # Daten vorbereiten
        data = {
            'Z-Star': [row[0] for row in rows],
            'Z-ANR': [row[1] for row in rows],
            'Z-CBR': [row[2] for row in rows],
            'Views': [row[3] for row in rows],
            'Likes': [row[4] for row in rows],
            'Comments': [row[5] for row in rows],
            'Shares': [row[6] for row in rows],
            'Followers': [row[7] for row in rows]
        }
        
        # Engagement Rate hinzufügen
        data['Engagement'] = [(likes + comments + shares) / max(views, 1) * 100 
                             for views, likes, comments, shares in zip(data['Views'], data['Likes'], data['Comments'], data['Shares'])]
        
        # Korrelationsmatrix berechnen
        import pandas as pd
        df = pd.DataFrame(data)
        corr_matrix = df.corr()
        
        # Heatmap erstellen
        plt.figure(figsize=(12, 10))
        mask = np.triu(np.ones_like(corr_matrix, dtype=bool))
        
        sns.heatmap(corr_matrix, mask=mask, annot=True, cmap='coolwarm', center=0,
                   square=True, linewidths=0.5, cbar_kws={"shrink": .8})
        
        plt.title('🔥 Score-Korrelations-Heatmap', fontsize=16, fontweight='bold', pad=20)
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            return f"Heatmap gespeichert: {save_path}"
        
        plt.show()
        return "Heatmap angezeigt"

# Beispiel-Nutzung
if __name__ == "__main__":
    visualizer = ScoreVisualizer()
    
    # Beispiel-Score-Daten
    example_data = {
        "components": {
            "anr": {
                "name": "Age-Normalized Rate",
                "value": 1.2,
                "weight": 0.5,
                "description": "Views pro Stunde, normalisiert nach Alter und Follower-Klasse"
            },
            "cbr": {
                "name": "Creator Baseline Ratio", 
                "value": 0.8,
                "weight": 0.3,
                "description": "Performance relativ zur Creator-Historie"
            },
            "engagement": {
                "name": "Engagement Rate",
                "value": 1.5,
                "weight": 0.2,
                "description": "Likes/Comments/Shares relativ zu Views"
            }
        },
        "raw_scores": {
            "views_per_hour": 1500.0,
            "engagement_rate": 0.08,
            "total_score": 1.15
        },
        "metadata": {
            "age_bucket": "1-3h",
            "follower_decile": 7,
            "views": 50000,
            "likes": 2500,
            "comments": 150,
            "shares": 80
        }
    }
    
    print("📊 Erstelle Score-Breakdown Chart...")
    visualizer.create_score_breakdown_chart(example_data, "score_breakdown.png")
    
    print("📈 Erstelle Trend-Analyse...")
    visualizer.create_trend_analysis(30, "trend_analysis.png")
    
    print("🔥 Erstelle Korrelations-Heatmap...")
    visualizer.create_heatmap("correlation_heatmap.png")
