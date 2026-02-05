#!/usr/bin/env python3
"""
Script to create database tables
"""
from app.database import engine, Base
from models.user import User
from models.resume import Resume
from models.project import Project
from models.chat import ChatSession, ChatMessage
from models.assistant import Assistant

def create_tables():
    """Create all database tables"""
    try:
        Base.metadata.create_all(bind=engine)
        print("✅ Database tables created successfully!")
    except Exception as e:
        print(f"❌ Error creating tables: {e}")

if __name__ == "__main__":
    create_tables()

