#!/usr/bin/env python3
"""
Script to recreate the database with updated schema
"""

import sqlite3
import os

def recreate_database():
    """Recreate the database with updated schema"""
    
    # Remove existing database file
    db_file = "interview_prep_new.db"
    if os.path.exists(db_file):
        os.remove(db_file)
        print(f"Removed existing database: {db_file}")
    
    # Create new database
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute("""
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email VARCHAR UNIQUE NOT NULL,
            username VARCHAR UNIQUE NOT NULL,
            hashed_password VARCHAR NOT NULL,
            full_name VARCHAR,
            is_active BOOLEAN DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME
        )
    """)
    
    # Create assistants table with enhanced fields
    cursor.execute("""
        CREATE TABLE assistants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name VARCHAR NOT NULL,
            model_name VARCHAR NOT NULL,
            system_prompt TEXT NOT NULL,
            template VARCHAR,
            is_active VARCHAR DEFAULT 'true',
            -- Enhanced Interview Configuration
            interview_type VARCHAR(50),
            difficulty_level VARCHAR(50),
            industry_focus VARCHAR(50),
            interview_style VARCHAR(50),
            specific_skills JSON,
            company_type VARCHAR(50),
            -- Interview Behavior Settings
            question_style VARCHAR(50),
            feedback_style VARCHAR(50),
            time_per_question INTEGER,
            max_questions INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
    
    # Create chat_sessions table with assistant_id
    cursor.execute("""
        CREATE TABLE chat_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            assistant_id INTEGER,
            session_name VARCHAR,
            is_active BOOLEAN DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (assistant_id) REFERENCES assistants (id)
        )
    """)
    
    # Create chat_messages table with message_metadata
    cursor.execute("""
        CREATE TABLE chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role VARCHAR NOT NULL,
            content TEXT NOT NULL,
            is_voice BOOLEAN DEFAULT 0,
            context_data JSON,
            message_metadata JSON,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES chat_sessions (id)
        )
    """)
    
    # Create resumes table with all required columns
    cursor.execute("""
        CREATE TABLE resumes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            filename VARCHAR NOT NULL,
            file_path VARCHAR NOT NULL,
            file_type VARCHAR NOT NULL,
            raw_text TEXT,
            skills JSON,
            experience_years INTEGER,
            education JSON,
            certifications JSON,
            summary TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
    
    # Create projects table with all required columns
    cursor.execute("""
        CREATE TABLE projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title VARCHAR NOT NULL,
            company VARCHAR NOT NULL,
            description TEXT NOT NULL,
            technologies JSON,
            duration VARCHAR,
            role VARCHAR,
            key_achievements JSON,
            skills_demonstrated JSON,
            complexity_score INTEGER,
            impact_summary TEXT,
            github_url VARCHAR,
            live_url VARCHAR,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    """)
    
    conn.commit()
    conn.close()
    
    print("Database recreated successfully with updated schema!")
    print("All tables created with proper columns including:")
    print("   - chat_sessions.assistant_id")
    print("   - chat_messages.message_metadata")
    print("   - assistants.enhanced_interview_fields")

if __name__ == "__main__":
    recreate_database()
