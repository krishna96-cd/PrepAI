#!/usr/bin/env python3
"""
Migration script to add assistant_id column to chat_sessions table
"""

import os
import sys
from sqlalchemy import create_engine, text

def run_migration():
    """Add assistant_id column to chat_sessions table"""
    
    # Create database engine with SQLite
    database_url = "sqlite:///./interview_prep.db"
    engine = create_engine(database_url)
    
    try:
        with engine.connect() as conn:
            # Check if assistant_id column already exists (SQLite syntax)
            result = conn.execute(text("""
                PRAGMA table_info(chat_sessions)
            """))
            
            columns = [row[1] for row in result.fetchall()]
            if 'assistant_id' in columns:
                print("✅ assistant_id column already exists in chat_sessions table")
                return
            
            # Add assistant_id column
            print("🔄 Adding assistant_id column to chat_sessions table...")
            conn.execute(text("""
                ALTER TABLE chat_sessions 
                ADD COLUMN assistant_id INTEGER
            """))
            
            # Commit the transaction
            conn.commit()
            print("✅ Successfully added assistant_id column to chat_sessions table")
            
    except Exception as e:
        print(f"❌ Error running migration: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_migration()
