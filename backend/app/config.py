# Hardcoded settings - no .env file needed
class Settings:
    # Database
    database_url: str = "sqlite:///./interview_prep.db"
    
    # OpenAI - Replace with your actual API key
    openai_api_key: str = "sk-your-actual-openai-key-here"
    
    # JWT
    secret_key: str = "your-secret-key-change-this-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Application
    debug: bool = True
    host: str = "0.0.0.0"
    port: int = 8000
    
    # CORS
    frontend_url: str = "http://localhost:3000"

# Create settings instance
settings = Settings()

