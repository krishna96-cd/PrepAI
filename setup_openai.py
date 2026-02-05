#!/usr/bin/env python3
"""
Setup script for OpenAI-based interview system
"""

import subprocess
import sys
import os

def install_requirements():
    """Install required Python packages"""
    print("Installing Python requirements...")
    
    requirements = [
        "openai>=1.0.0",
        "fastapi>=0.100.0",
        "uvicorn>=0.20.0",
        "sqlalchemy>=2.0.0",
        "pydantic>=2.0.0",
        "python-multipart>=0.0.6",
        "python-jose[cryptography]>=3.3.0",
        "passlib[bcrypt]>=1.7.4",
        "python-dotenv>=1.0.0"
    ]
    
    for requirement in requirements:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", requirement])
            print(f"✅ Installed {requirement}")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install {requirement}: {e}")
            return False
    
    return True

def create_env_file():
    """Create .env file with OpenAI configuration"""
    env_content = """# OpenAI Configuration
OPENAI_API_KEY=sk-your-openai-key-here

# Database
DATABASE_URL=sqlite:///./interview_prep.db

# JWT
SECRET_KEY=your-secret-key-change-this-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Application
DEBUG=true
HOST=0.0.0.0
PORT=8000

# CORS
FRONTEND_URL=http://localhost:3000
"""
    
    if not os.path.exists(".env"):
        with open(".env", "w") as f:
            f.write(env_content)
        print("✅ Created .env file")
    else:
        print("⚠️  .env file already exists")

def main():
    print("🚀 Setting up OpenAI-based Interview System")
    print("=" * 50)
    
    # Install requirements
    if not install_requirements():
        print("❌ Failed to install requirements")
        return False
    
    # Create .env file
    create_env_file()
    
    print("\n✅ Setup complete!")
    print("\n📋 Next steps:")
    print("1. Add your OpenAI API key to .env file")
    print("2. Start the OpenAI WebSocket server:")
    print("   python backend/websocket_server_openai.py")
    print("3. Start the main backend:")
    print("   python backend/main.py")
    print("4. Start the frontend:")
    print("   cd frontend && npm start")
    
    print("\n🎯 Features:")
    print("• OpenAI Whisper for Speech-to-Text")
    print("• GPT-4o for advanced AI responses")
    print("• GPT-4o-mini-tts for Text-to-Speech")
    print("• Enhanced accuracy and natural responses")
    
    return True

if __name__ == "__main__":
    main()
