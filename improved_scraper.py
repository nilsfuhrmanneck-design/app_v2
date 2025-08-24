#!/usr/bin/env python3
"""
Improved TikTok Scraper with better data validation
"""

import sys
import os
sys.path.insert(0, 'src')

from tiktok_scraper_complete import TikTokScraperGUI
import sqlite3
import json
from datetime import datetime

class ImprovedTikTokScraper(TikTokScraperGUI):
    """Improved TikTok Scraper with enhanced data validation"""
    
    def __init__(self):
        super().__init__()
        self.data_validation_enabled = True
        self.min_required_fields = ['video_id', 'url', 'author_username', 'play_count']
        
        # Stelle sicher, dass Performance-Spalten existieren
        self.ensure_performance_columns()
    
    def validate_video_data(self, video_data):
        """Validate video data before saving to database"""
        if not self.data_validation_enabled:
            return True, "Validation disabled"
        
        # Check for required fields
        for field in self.min_required_fields:
            if field not in video_data or not video_data[field]:
                return False, f"Missing required field: {field}"
        
        # Validate video_id format (should be numeric)
        try:
            int(video_data['video_id'])
        except (ValueError, TypeError):
            return False, f"Invalid video_id format: {video_data['video_id']}"
        
        # Validate URL format
        url = video_data.get('url', '')
        if not url.startswith('http'):
            return False, f"Invalid URL format: {url}"
        
        # Validate author_username (should not be N/A, unknown, or empty)
        author = video_data.get('author_username', '')
        if not author or author.lower() in ['n/a', 'unknown', '']:
            return False, f"Invalid author_username: {author}"
        
        # Validate play_count (should be positive integer)
        try:
            play_count = int(video_data.get('play_count', 0))
            if play_count <= 0:
                return False, f"Invalid play_count: {play_count}"
        except (ValueError, TypeError):
            return False, f"Invalid play_count format: {video_data.get('play_count')}"
        
        # Validate raw_json if present
        raw_json = video_data.get('raw_json', '')
        if raw_json:
            try:
                json.loads(raw_json)
            except json.JSONDecodeError:
                return False, "Invalid JSON in raw_json field"
        
        return True, "Data validation passed"
    
    def save_video_to_database(self, video_data):
        """Save video data to database with validation"""
        # Validate data before saving
        is_valid, message = self.validate_video_data(video_data)
        
        if not is_valid:
            print(f"❌ Data validation failed: {message}")
            print(f"   Video ID: {video_data.get('video_id', 'N/A')}")
            print(f"   Author: {video_data.get('author_username', 'N/A')}")
            return False
        
        # Check if video already exists
        conn = sqlite3.connect('tiktok_scraper.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT video_id FROM videos WHERE video_id = ?", (video_data['video_id'],))
        existing = cursor.fetchone()
        
        if existing:
            print(f"⚠️ Video {video_data['video_id']} already exists, skipping")
            conn.close()
            return True
        
        # Insert validated data
        try:
            cursor.execute("""
                INSERT INTO videos (
                    video_id, url, author_username, author_id, create_time,
                    duration_s, play_count, digg_count, comment_count, share_count,
                    music_id, music_title, pulled_at, source_type, source_value,
                    raw_json, created_at, updated_at, creator_name, hashtag
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                video_data.get('video_id'),
                video_data.get('url'),
                video_data.get('author_username'),
                video_data.get('author_id'),
                video_data.get('create_time'),
                video_data.get('duration_s'),
                video_data.get('play_count'),
                video_data.get('digg_count'),
                video_data.get('comment_count'),
                video_data.get('share_count'),
                video_data.get('music_id'),
                video_data.get('music_title'),
                video_data.get('pulled_at'),
                video_data.get('source_type'),
                video_data.get('source_value'),
                video_data.get('raw_json'),
                datetime.now().isoformat(),
                datetime.now().isoformat(),
                video_data.get('creator_name'),
                video_data.get('hashtag')
            ))
            
            conn.commit()
            print(f"✅ Saved validated video: {video_data['video_id']} by {video_data['author_username']}")
            return True
            
        except Exception as e:
            print(f"❌ Error saving video {video_data['video_id']}: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def process_scraped_data(self, scraped_items):
        """Process scraped data with improved validation"""
        print(f"🔍 Processing {len(scraped_items)} scraped items with validation...")
        
        valid_count = 0
        invalid_count = 0
        
        for item in scraped_items:
            # Enhanced data processing
            processed_item = self.process_item(item)
            
            if processed_item:
                if self.save_video_to_database(processed_item):
                    valid_count += 1
                else:
                    invalid_count += 1
            else:
                invalid_count += 1
        
        print(f"📊 Processing complete:")
        print(f"   ✅ Valid videos saved: {valid_count}")
        print(f"   ❌ Invalid videos rejected: {invalid_count}")
        print(f"   📈 Success rate: {valid_count/(valid_count+invalid_count)*100:.1f}%" if (valid_count+invalid_count) > 0 else "   📈 No data processed")
        
        return valid_count, invalid_count
    
    def process_item(self, item):
        """Process individual scraped item with validation"""
        try:
            # Extract and validate video ID
            video_id = item.get('id') or item.get('video_id')
            if not video_id:
                print("❌ Missing video ID in item")
                return None
            
            # Extract and validate author information
            author_username = self.extract_author_username(item)
            if not author_username or author_username.lower() in ['n/a', 'unknown', '']:
                print(f"❌ Invalid author for video {video_id}: {author_username}")
                return None
            
            # Extract and validate URL
            url = item.get('webVideoUrl') or item.get('url')
            if not url or not url.startswith('http'):
                print(f"❌ Invalid URL for video {video_id}: {url}")
                return None
            
            # Extract and validate play count
            play_count = self.extract_play_count(item)
            if not play_count or play_count <= 0:
                print(f"❌ Invalid play count for video {video_id}: {play_count}")
                return None
            
            # Build processed item
            processed_item = {
                'video_id': str(video_id),
                'url': url,
                'author_username': author_username,
                'author_id': item.get('authorMeta', {}).get('id') or item.get('author_id'),
                'create_time': item.get('createTimeISO') or item.get('create_time'),
                'duration_s': item.get('duration') or item.get('duration_s'),
                'play_count': play_count,
                'digg_count': item.get('diggCount') or item.get('digg_count', 0),
                'comment_count': item.get('commentCount') or item.get('comment_count', 0),
                'share_count': item.get('shareCount') or item.get('share_count', 0),
                'music_id': item.get('musicMeta', {}).get('id') or item.get('music_id'),
                'music_title': item.get('musicMeta', {}).get('title') or item.get('music_title'),
                'pulled_at': datetime.now().isoformat(),
                'source_type': item.get('source_type', 'unknown'),
                'source_value': item.get('source_value', ''),
                'raw_json': json.dumps(item) if item else '',
                'creator_name': author_username,
                'hashtag': item.get('hashtag', '')
            }
            
            return processed_item
            
        except Exception as e:
            print(f"❌ Error processing item: {e}")
            return None
    
    def extract_author_username(self, item):
        """Extract author username with fallback logic"""
        # Try multiple possible fields
        author_fields = [
            'authorMeta.name',
            'authorMeta.nickName', 
            'author.uniqueId',
            'author.nickname',
            'author_username',
            'author_name'
        ]
        
        for field in author_fields:
            if '.' in field:
                # Handle nested fields
                parts = field.split('.')
                value = item
                for part in parts:
                    if isinstance(value, dict) and part in value:
                        value = value[part]
                    else:
                        value = None
                        break
            else:
                value = item.get(field)
            
            if value and value.strip() and value.lower() not in ['n/a', 'unknown', '']:
                return value.strip()
        
        return None
    
    def extract_play_count(self, item):
        """Extract play count with fallback logic"""
        # Try multiple possible fields
        play_count_fields = [
            'playCount',
            'stats.playCount',
            'play_count',
            'views'
        ]
        
        for field in play_count_fields:
            if '.' in field:
                # Handle nested fields
                parts = field.split('.')
                value = item
                for part in parts:
                    if isinstance(value, dict) and part in value:
                        value = value[part]
                    else:
                        value = None
                        break
            else:
                value = item.get(field)
            
            if value:
                try:
                    count = int(value)
                    if count > 0:
                        return count
                except (ValueError, TypeError):
                    continue
        
        return None

def main():
    """Main function to run improved scraper"""
    print("🚀 Starting Improved TikTok Scraper")
    print("=" * 50)
    
    # Start the application
    import sys
    from PyQt6.QtWidgets import QApplication
    
    qt_app = QApplication(sys.argv)
    app = ImprovedTikTokScraper()
    app.show()
    sys.exit(qt_app.exec())

if __name__ == "__main__":
    main()
