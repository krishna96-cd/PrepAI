from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Project(Base):
    __tablename__ = "projects"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Project details
    title = Column(String, nullable=False)
    company = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    technologies = Column(JSON, nullable=True)  # List of technologies used
    duration = Column(String, nullable=True)  # e.g., "6 months", "1 year"
    role = Column(String, nullable=True)  # e.g., "Software Engineer", "Team Lead"
    
    # Analysis results
    key_achievements = Column(JSON, nullable=True)  # List of key achievements
    skills_demonstrated = Column(JSON, nullable=True)  # List of skills demonstrated
    complexity_score = Column(Integer, nullable=True)  # 1-10 scale
    impact_summary = Column(Text, nullable=True)  # AI-generated impact summary
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="projects")
