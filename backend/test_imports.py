#!/usr/bin/env python3
"""
Script to test all imports
"""
try:
    print("Testing imports...")
    
    # Test basic imports
    from app.config import settings
    print("✅ Config imported")
    
    from app.database import get_db, engine
    print("✅ Database imported")
    
    from app.auth import get_current_user
    print("✅ Auth imported")
    
    # Test model imports
    from models.user import User
    print("✅ User model imported")
    
    from models.assistant import Assistant
    print("✅ Assistant model imported")
    
    from models.resume import Resume
    print("✅ Resume model imported")
    
    from models.project import Project
    print("✅ Project model imported")
    
    from models.chat import ChatSession, ChatMessage
    print("✅ Chat models imported")
    
    # Test route imports
    from routes.auth import router as auth_router
    print("✅ Auth routes imported")
    
    from routes.assistant import router as assistant_router
    print("✅ Assistant routes imported")
    
    from routes.resume import router as resume_router
    print("✅ Resume routes imported")
    
    from routes.projects import router as projects_router
    print("✅ Projects routes imported")
    
    from routes.chat import router as chat_router
    print("✅ Chat routes imported")
    
    # Test service imports
    from services.resume_analyzer import ResumeAnalyzer
    print("✅ Resume analyzer imported")
    
    from services.chat_service import ChatService
    print("✅ Chat service imported")
    
    print("\n🎉 All imports successful!")
    
except Exception as e:
    print(f"❌ Import error: {e}")
    import traceback
    traceback.print_exc()

