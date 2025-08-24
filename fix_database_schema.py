#!/usr/bin/env python3
"""
Script to fix the database schema by adding missing scoring columns
"""

import sqlite3
import sys

def add_missing_columns():
    """Add missing scoring columns to the videos table"""
    
    db_path = "tiktok_scraper.db"
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check existing columns
        cursor.execute("PRAGMA table_info(videos)")
        existing_columns = [row[1] for row in cursor.fetchall()]
        
        print("Existing columns:", existing_columns)
        
        # Define the missing columns to add
        missing_columns = [
            ("score_z_anr", "REAL"),
            ("score_z_cbr", "REAL"), 
            ("score_s_raw", "REAL"),
            ("score_z_star", "REAL"),
            ("age_bucket", "TEXT"),
            ("follower_decile", "INTEGER"),
            ("views_per_hour", "REAL"),
            ("downloaded_at", "TEXT"),
            ("download_metadata", "TEXT")
        ]
        
        # Add missing columns
        for column_name, column_type in missing_columns:
            if column_name not in existing_columns:
                print(f"Adding column: {column_name} ({column_type})")
                cursor.execute(f"ALTER TABLE videos ADD COLUMN {column_name} {column_type}")
            else:
                print(f"Column {column_name} already exists")
        
        # Commit changes
        conn.commit()
        
        # Verify the changes
        cursor.execute("PRAGMA table_info(videos)")
        updated_columns = [row[1] for row in cursor.fetchall()]
        print("\nUpdated columns:", updated_columns)
        
        conn.close()
        print("\n✅ Database schema updated successfully!")
        
    except Exception as e:
        print(f"❌ Error updating database schema: {e}")
        sys.exit(1)

if __name__ == "__main__":
    add_missing_columns()
