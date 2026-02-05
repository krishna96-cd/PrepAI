from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Assistant(Base):
    __tablename__ = "assistants"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Basic Assistant configuration
    name = Column(String, nullable=False)
    model_name = Column(String, nullable=False)  # e.g., "gpt-3.5-turbo", "claude-3-opus"
    system_prompt = Column(Text, nullable=False)
    
    # Enhanced Interview Configuration
    interview_type = Column(String, nullable=True)  # "technical", "behavioral", "product", "system_design"
    difficulty_level = Column(String, nullable=True)  # "junior", "mid", "senior", "lead"
    industry_focus = Column(String, nullable=True)  # "tech", "finance", "healthcare", "startup", "enterprise"
    interview_style = Column(String, nullable=True)  # "formal", "casual", "technical", "conversational"
    specific_skills = Column(JSON, nullable=True)  # ["Python", "React", "System Design", "Leadership"]
    company_type = Column(String, nullable=True)  # "FAANG", "startup", "enterprise", "consulting"
    
    # Interview Behavior Settings
    question_style = Column(String, nullable=True)  # "direct", "scenario_based", "open_ended"
    feedback_style = Column(String, nullable=True)  # "detailed", "brief", "encouraging", "challenging"
    time_per_question = Column(Integer, nullable=True)  # minutes per question
    max_questions = Column(Integer, nullable=True)  # maximum questions in session
    
    # Optional fields for future enhancement
    template = Column(String, nullable=True)  # e.g., "Custom", "Interview Coach"
    is_active = Column(String, default="true")  # For enabling/disabling assistants
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="assistants")
    chat_sessions = relationship("ChatSession", back_populates="assistant")

