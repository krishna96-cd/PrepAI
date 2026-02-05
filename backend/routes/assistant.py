from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from models.user import User
from models.assistant import Assistant

router = APIRouter(prefix="/assistants", tags=["assistants"])

class AssistantCreate(BaseModel):
    # Basic fields
    name: str
    model_name: str
    system_prompt: str
    template: str = "Custom"
    
    # Enhanced Interview Configuration
    interview_type: Optional[str] = None
    difficulty_level: Optional[str] = None
    industry_focus: Optional[str] = None
    interview_style: Optional[str] = None
    specific_skills: Optional[List[str]] = None
    company_type: Optional[str] = None
    
    # Interview Behavior Settings
    question_style: Optional[str] = None
    feedback_style: Optional[str] = None
    time_per_question: Optional[int] = None
    max_questions: Optional[int] = None

class AssistantResponse(BaseModel):
    id: int
    name: str
    model_name: str
    system_prompt: str
    template: str
    is_active: str
    
    # Enhanced fields
    interview_type: Optional[str] = None
    difficulty_level: Optional[str] = None
    industry_focus: Optional[str] = None
    interview_style: Optional[str] = None
    specific_skills: Optional[List[str]] = None
    company_type: Optional[str] = None
    question_style: Optional[str] = None
    feedback_style: Optional[str] = None
    time_per_question: Optional[int] = None
    max_questions: Optional[int] = None
    
    created_at: str
    updated_at: Optional[str] = None
    
    class Config:
        from_attributes = True

class AssistantUpdate(BaseModel):
    name: Optional[str] = None
    model_name: Optional[str] = None
    system_prompt: Optional[str] = None
    template: Optional[str] = None
    
    # Enhanced fields
    interview_type: Optional[str] = None
    difficulty_level: Optional[str] = None
    industry_focus: Optional[str] = None
    interview_style: Optional[str] = None
    specific_skills: Optional[List[str]] = None
    company_type: Optional[str] = None
    question_style: Optional[str] = None
    feedback_style: Optional[str] = None
    time_per_question: Optional[int] = None
    max_questions: Optional[int] = None

@router.post("/", response_model=AssistantResponse)
def create_assistant(
    assistant: AssistantCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new AI assistant."""
    
    # Validate model name
    valid_models = [
        "gpt-3.5-turbo",
        "gpt-4",
        "gpt-4-turbo",
        "claude-3-opus",
        "claude-3-sonnet",
        "claude-3-haiku",
        "auto"
    ]
    
    if assistant.model_name not in valid_models:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid model. Must be one of: {', '.join(valid_models)}"
        )
    
    # Create assistant with enhanced fields
    db_assistant = Assistant(
        user_id=current_user.id,
        name=assistant.name,
        model_name=assistant.model_name,
        system_prompt=assistant.system_prompt,
        template=assistant.template,
        # Enhanced Interview Configuration
        interview_type=assistant.interview_type,
        difficulty_level=assistant.difficulty_level,
        industry_focus=assistant.industry_focus,
        interview_style=assistant.interview_style,
        specific_skills=assistant.specific_skills,
        company_type=assistant.company_type,
        # Interview Behavior Settings
        question_style=assistant.question_style,
        feedback_style=assistant.feedback_style,
        time_per_question=assistant.time_per_question,
        max_questions=assistant.max_questions
    )
    
    db.add(db_assistant)
    db.commit()
    db.refresh(db_assistant)
    
    return AssistantResponse(
        id=db_assistant.id,
        name=db_assistant.name,
        model_name=db_assistant.model_name,
        system_prompt=db_assistant.system_prompt,
        template=db_assistant.template,
        is_active=db_assistant.is_active,
        created_at=db_assistant.created_at.isoformat(),
        updated_at=db_assistant.updated_at.isoformat() if db_assistant.updated_at else None
    )

@router.get("/", response_model=List[AssistantResponse])
def get_assistants(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all assistants for the current user."""
    assistants = db.query(Assistant).filter(Assistant.user_id == current_user.id).all()
    
    return [
        AssistantResponse(
            id=assistant.id,
            name=assistant.name,
            model_name=assistant.model_name,
            system_prompt=assistant.system_prompt,
            template=assistant.template,
            is_active=assistant.is_active,
            created_at=assistant.created_at.isoformat(),
            updated_at=assistant.updated_at.isoformat() if assistant.updated_at else None
        )
        for assistant in assistants
    ]

@router.get("/{assistant_id}", response_model=AssistantResponse)
def get_assistant(
    assistant_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific assistant by ID."""
    assistant = db.query(Assistant).filter(
        Assistant.id == assistant_id,
        Assistant.user_id == current_user.id
    ).first()
    
    if not assistant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assistant not found"
        )
    
    return AssistantResponse(
        id=assistant.id,
        name=assistant.name,
        model_name=assistant.model_name,
        system_prompt=assistant.system_prompt,
        template=assistant.template,
        is_active=assistant.is_active,
        created_at=assistant.created_at.isoformat(),
        updated_at=assistant.updated_at.isoformat() if assistant.updated_at else None
    )

@router.put("/{assistant_id}", response_model=AssistantResponse)
def update_assistant(
    assistant_id: int,
    assistant_update: AssistantUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update an assistant."""
    assistant = db.query(Assistant).filter(
        Assistant.id == assistant_id,
        Assistant.user_id == current_user.id
    ).first()
    
    if not assistant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assistant not found"
        )
    
    # Update fields if provided
    if assistant_update.name is not None:
        assistant.name = assistant_update.name
    if assistant_update.model_name is not None:
        assistant.model_name = assistant_update.model_name
    if assistant_update.system_prompt is not None:
        assistant.system_prompt = assistant_update.system_prompt
    if assistant_update.template is not None:
        assistant.template = assistant_update.template
    
    db.commit()
    db.refresh(assistant)
    
    return AssistantResponse(
        id=assistant.id,
        name=assistant.name,
        model_name=assistant.model_name,
        system_prompt=assistant.system_prompt,
        template=assistant.template,
        is_active=assistant.is_active,
        created_at=assistant.created_at.isoformat(),
        updated_at=assistant.updated_at.isoformat() if assistant.updated_at else None
    )

@router.delete("/{assistant_id}")
def delete_assistant(
    assistant_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete an assistant."""
    assistant = db.query(Assistant).filter(
        Assistant.id == assistant_id,
        Assistant.user_id == current_user.id
    ).first()
    
    if not assistant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assistant not found"
        )
    
    db.delete(assistant)
    db.commit()
    
    return {"message": "Assistant deleted successfully"}

@router.get("/models/available")
def get_available_models():
    """Get list of available AI models."""
    return {
        "models": [
            {"id": "auto", "name": "Auto (Recommended)", "description": "Automatically select the best model"},
            {"id": "gpt-3.5-turbo", "name": "GPT-3.5 Turbo", "description": "Fast and efficient for most tasks"},
            {"id": "gpt-4", "name": "GPT-4", "description": "Most capable model for complex tasks"},
            {"id": "gpt-4-turbo", "name": "GPT-4 Turbo", "description": "Latest GPT-4 with improved performance"},
            {"id": "claude-3-haiku", "name": "Claude 3 Haiku", "description": "Fast and lightweight Claude model"},
            {"id": "claude-3-sonnet", "name": "Claude 3 Sonnet", "description": "Balanced performance and capability"},
            {"id": "claude-3-opus", "name": "Claude 3 Opus", "description": "Most capable Claude model"}
        ]
    }
