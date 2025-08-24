#!/usr/bin/env python3
"""
TikTok Metadata Analyzer
Analysiert gespeicherte Metadaten und berechnet Scores für alle Videos
"""

import os
import json
import sqlite3
from datetime import datetime
from typing import Dict, List, Any

class MetadataAnalyzer:
    """Analysiert gespeicherte Metadaten und berechnet Scores"""
    
    def __init__(self, downloads_dir: str = "downloads", db_path: str = "tiktok_scraper.db"):
        self.downloads_dir = downloads_dir
        self.db_path = db_path
        self.metadata_dir = os.path.join(downloads_dir, "metadata")
        
        # Standard-Gewichtungen
        self.weights = {
            "views_weight": 0.4,
            "engagement_weight": 0.2,
            "creator_weight": 0.2,
            "audio_weight": 0.2
        }
    
    def load_all_metadata(self) -> List[Dict[str, Any]]:
        """Lädt alle gespeicherten Metadaten-Dateien"""
        if not os.path.exists(self.metadata_dir):
            print(f"❌ Metadaten-Ordner nicht gefunden: {self.metadata_dir}")
            return []
        
        metadata_files = [f for f in os.listdir(self.metadata_dir) if f.endswith('_metadata.json')]
        all_metadata = []
        
        print(f"📁 Lade {len(metadata_files)} Metadaten-Dateien...")
        
        for filename in metadata_files:
            try:
                filepath = os.path.join(self.metadata_dir, filename)
                with open(filepath, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                    all_metadata.append(metadata)
            except Exception as e:
                print(f"❌ Fehler beim Laden von {filename}: {e}")
        
        print(f"✅ {len(all_metadata)} Metadaten erfolgreich geladen")
        return all_metadata
    
    def calculate_video_score(self, metadata: Dict[str, Any]) -> float:
        """Berechnet einen Score für ein Video basierend auf den Metadaten"""
        play_count = metadata.get("play_count", 0)
        digg_count = metadata.get("digg_count", 0)
        comment_count = metadata.get("comment_count", 0)
        share_count = metadata.get("share_count", 0)
        
        # Views-Score (normalisiert auf Millionen)
        views_score = min(play_count / 1000000, 10.0) * self.weights["views_weight"]
        
        # Engagement-Score (Likes + Comments + Shares relativ zu Views)
        engagement_rate = (digg_count + comment_count + share_count) / max(play_count, 1)
        engagement_score = min(engagement_rate * 100, 10.0) * self.weights["engagement_weight"]
        
        # Creator-Score (basierend auf Follower-Zahl aus raw_api_data)
        creator_followers = 0
        if "raw_api_data" in metadata:
            creator_followers = metadata["raw_api_data"].get("author", {}).get("followerCount", 0)
        creator_score = min(creator_followers / 1000000, 10.0) * self.weights["creator_weight"]
        
        # Audio-Score (basierend auf Musik-Popularität)
        music_play_count = 0
        if "raw_api_data" in metadata:
            music_play_count = metadata["raw_api_data"].get("musicMeta", {}).get("playCount", 0)
        audio_score = min(music_play_count / 1000000, 10.0) * self.weights["audio_weight"]
        
        # Gesamtscore
        total_score = views_score + engagement_score + creator_score + audio_score
        
        return round(total_score, 2)
    
    def analyze_all_videos(self, threshold: float = 2.0) -> Dict[str, Any]:
        """Analysiert alle Videos und berechnet Scores"""
        all_metadata = self.load_all_metadata()
        
        if not all_metadata:
            return {"error": "Keine Metadaten gefunden"}
        
        # Berechne Scores für alle Videos
        scored_videos = []
        for metadata in all_metadata:
            score = self.calculate_video_score(metadata)
            decision = "accepted" if score >= threshold else "rejected"
            
            scored_video = {
                "video_id": metadata.get("video_id", ""),
                "author_username": metadata.get("author_username", ""),
                "play_count": metadata.get("play_count", 0),
                "digg_count": metadata.get("digg_count", 0),
                "comment_count": metadata.get("comment_count", 0),
                "share_count": metadata.get("share_count", 0),
                "score": score,
                "decision": decision,
                "description": metadata.get("description", "")[:100] + "..." if len(metadata.get("description", "")) > 100 else metadata.get("description", "")
            }
            scored_videos.append(scored_video)
        
        # Sortiere nach Score (höchste zuerst)
        scored_videos.sort(key=lambda x: x["score"], reverse=True)
        
        # Statistiken berechnen
        total_videos = len(scored_videos)
        accepted_videos = [v for v in scored_videos if v["decision"] == "accepted"]
        rejected_videos = [v for v in scored_videos if v["decision"] == "rejected"]
        
        avg_score = sum(v["score"] for v in scored_videos) / total_videos if total_videos > 0 else 0
        max_score = max(v["score"] for v in scored_videos) if scored_videos else 0
        min_score = min(v["score"] for v in scored_videos) if scored_videos else 0
        
        # Top Videos (Top 10)
        top_videos = scored_videos[:10]
        
        # Ergebnisse
        results = {
            "total_videos": total_videos,
            "accepted_videos": len(accepted_videos),
            "rejected_videos": len(rejected_videos),
            "acceptance_rate": len(accepted_videos) / total_videos * 100 if total_videos > 0 else 0,
            "avg_score": round(avg_score, 2),
            "max_score": max_score,
            "min_score": min_score,
            "threshold": threshold,
            "top_videos": top_videos,
            "all_videos": scored_videos
        }
        
        return results
    
    def print_analysis(self, results: Dict[str, Any]):
        """Gibt die Analyse-Ergebnisse aus"""
        print("\n" + "="*60)
        print("📊 TIKTOK METADATA ANALYSE")
        print("="*60)
        
        if "error" in results:
            print(f"❌ {results['error']}")
            return
        
        print(f"📁 Gesamtvideos: {results['total_videos']}")
        print(f"✅ Akzeptiert: {results['accepted_videos']} ({results['acceptance_rate']:.1f}%)")
        print(f"❌ Abgelehnt: {results['rejected_videos']} ({100 - results['acceptance_rate']:.1f}%)")
        print(f"📊 Durchschnittsscore: {results['avg_score']}")
        print(f"🏆 Höchster Score: {results['max_score']}")
        print(f"📉 Niedrigster Score: {results['min_score']}")
        print(f"🎯 Schwellenwert: {results['threshold']}")
        
        print("\n🏆 TOP 10 VIDEOS:")
        print("-" * 60)
        for i, video in enumerate(results['top_videos'], 1):
            print(f"{i:2d}. Score: {video['score']:5.2f} | "
                  f"@{video['author_username']:20s} | "
                  f"Views: {video['play_count']:8,} | "
                  f"Likes: {video['digg_count']:6,}")
            print(f"    {video['description']}")
            print()
    
    def save_to_database(self, results: Dict[str, Any]):
        """Speichert die Analyse-Ergebnisse in der Datenbank"""
        if "error" in results:
            print(f"❌ Kann nicht in Datenbank speichern: {results['error']}")
            return
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Stelle sicher, dass die videos-Tabelle existiert
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS videos (
                    video_id TEXT PRIMARY KEY,
                    url TEXT,
                    author_username TEXT,
                    author_id TEXT,
                    create_time TEXT,
                    duration_s INTEGER,
                    play_count INTEGER,
                    digg_count INTEGER,
                    comment_count INTEGER,
                    share_count INTEGER,
                    music_id TEXT,
                    music_title TEXT,
                    pulled_at TEXT,
                    source_type TEXT,
                    source_value TEXT,
                    score REAL,
                    decision TEXT,
                    local_path TEXT,
                    raw_json TEXT
                )
            """)
            
            # Aktualisiere Scores für alle Videos
            updated_count = 0
            for video in results['all_videos']:
                cursor.execute("""
                    UPDATE videos 
                    SET score = ?, decision = ?
                    WHERE video_id = ?
                """, (video['score'], video['decision'], video['video_id']))
                
                if cursor.rowcount > 0:
                    updated_count += 1
            
            conn.commit()
            conn.close()
            
            print(f"💾 {updated_count} Videos in Datenbank aktualisiert")
            
        except Exception as e:
            print(f"❌ Fehler beim Speichern in Datenbank: {e}")

def main():
    """Hauptfunktion"""
    print("🎵 TikTok Metadata Analyzer")
    print("=" * 40)
    
    # Analyzer erstellen
    analyzer = MetadataAnalyzer()
    
    # Alle Videos analysieren
    results = analyzer.analyze_all_videos(threshold=2.0)
    
    # Ergebnisse ausgeben
    analyzer.print_analysis(results)
    
    # In Datenbank speichern
    analyzer.save_to_database(results)
    
    print("\n✅ Analyse abgeschlossen!")

if __name__ == "__main__":
    main()
