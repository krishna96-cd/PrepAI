from sqlalchemy import Column, Integer, String, DateTime, Text, ForeignKey, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from app.database import Base

class Resume(Base):
    __tablename__ = "resumes"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_type = Column(String, nullable=False)  # pdf, docx, txt
    
    # Extracted content
    raw_text = Column(Text, nullable=True)
    
    # Analysis results
    skills = Column(JSON, nullable=True)  # List of skills
    experience_years = Column(Integer, nullable=True)
    education = Column(JSON, nullable=True)  # List of education entries
    certifications = Column(JSON, nullable=True)  # List of certifications
    summary = Column(Text, nullable=True)  # AI-generated summary
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="resumes")
