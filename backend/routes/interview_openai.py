from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
import json

from app.database import get_db
from app.auth import get_current_user
from models.user import User
from models.assistant import Assistant
from models.chat import ChatSession, ChatMessage
from services.tts_service import tts_service
import openai
from app.config import settings

# Set OpenAI API key
openai.api_key = settings.openai_api_key

router = APIRouter()

# Pydantic models
class InterviewSessionCreate(BaseModel):
    assistant_id: int
    session_name: Optional[str] = None

class InterviewSessionResponse(BaseModel):
    id: int
    assistant_id: int
    session_name: str
    created_at: str
    status: str
    trained_prompt: str

class TranscriptionRequest(BaseModel):
    session_id: int
    text: str
    speaker: str
    timestamp: str

class AIResponseRequest(BaseModel):
    session_id: int
    question: str
    context: List[str] = []

class AIResponseResponse(BaseModel):
    response: str
    confidence: float
    context_used: List[str]
    audio_data: Optional[str] = None  # Base64 encoded audio

async def get_user_resume_data(user_id: int, db: Session) -> dict:
    """Get user's resume data for training"""
    from models.resume import Resume
    
    resume = db.query(Resume).filter(Resume.user_id == user_id).first()
    if not resume:
        return {}
    
    return {
        "user_name": resume.filename.split('.')[0],
        "skills": resume.skills or [],
        "experience_years": resume.experience_years or 0,
        "education": resume.education or [],
        "certifications": resume.certifications or [],
        "summary": resume.summary or ""
    }

async def create_interview_prompt(assistant: Assistant, user_resume: dict) -> str:
    """Create a specialized interview prompt using OpenAI's advanced capabilities"""
    
    # Base assistant prompt
    base_prompt = assistant.system_prompt or "You are a helpful interview assistant."
    
    # Enhanced Interview Configuration
    interview_config = f"""
Interview Configuration:
- Type: {assistant.interview_type or 'General Interview'}
- Difficulty: {assistant.difficulty_level or 'Mid-level'}
- Industry Focus: {assistant.industry_focus or 'Technology'}
- Style: {assistant.interview_style or 'Professional'}
- Company Type: {assistant.company_type or 'Tech Company'}
- Target Skills: {', '.join(assistant.specific_skills or [])}
- Question Style: {assistant.question_style or 'Balanced'}
- Feedback Style: {assistant.feedback_style or 'Encouraging'}
- Time per Question: {assistant.time_per_question or 5} minutes
- Max Questions: {assistant.max_questions or 10}
"""
    
    # Resume data
    resume_text = ""
    if user_resume:
        resume_text = f"""
Candidate Background:
- Name: {user_resume.get('user_name', 'Candidate')}
- Skills: {', '.join(user_resume.get('skills', []))}
- Experience: {user_resume.get('experience_years', 0)} years
- Education: {user_resume.get('education', 'Not specified')}
- Summary: {user_resume.get('summary', 'Not provided')}
- Certifications: {', '.join(user_resume.get('certifications', []))}
"""
    
    # Create specialized prompt with OpenAI's advanced capabilities
    specialized_prompt = f"""
{base_prompt}

{interview_config}

{resume_text}

You are conducting a {assistant.interview_type or 'professional'} interview with this candidate. 
Adapt your questions and feedback style based on their experience level ({assistant.difficulty_level or 'mid-level'}) 
and focus on {', '.join(assistant.specific_skills or ['their core skills'])}.

Interview Guidelines:
- Ask {assistant.question_style or 'balanced'} questions appropriate for {assistant.difficulty_level or 'mid-level'} candidates
- Focus on {assistant.industry_focus or 'technology'} industry context
- Maintain a {assistant.interview_style or 'professional'} tone
- Provide {assistant.feedback_style or 'encouraging'} feedback
- Allow {assistant.time_per_question or 5} minutes per question
- Ask up to {assistant.max_questions or 10} questions total

Use OpenAI's advanced understanding to:
1. Provide contextual follow-up questions
2. Give detailed technical feedback
3. Assess both technical and soft skills
4. Adapt difficulty based on responses
5. Provide actionable improvement suggestions

Current conversation context:
"""
    
    return specialized_prompt

@router.post("/create-session", response_model=InterviewSessionResponse)
async def create_interview_session(
    session_data: InterviewSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create interview session with OpenAI's advanced training"""
    
    # Get the assistant
    assistant = db.query(Assistant).filter(Assistant.id == session_data.assistant_id).first()
    if not assistant:
        raise HTTPException(status_code=404, detail="Assistant not found")
    
    # Get user's resume data
    user_resume = await get_user_resume_data(current_user.id, db)
    
    # Create specialized prompt with OpenAI capabilities
    interview_prompt = await create_interview_prompt(assistant, user_resume)
    
    # Create chat session
    chat_session = ChatSession(
        user_id=current_user.id,
        session_name=session_data.session_name or f"Interview with {assistant.name}",
        assistant_id=assistant.id
    )
    
    db.add(chat_session)
    db.commit()
    db.refresh(chat_session)
    
    # Store the trained prompt as system message
    initial_message = ChatMessage(
        session_id=chat_session.id,
        content=interview_prompt,
        role="system",
        message_metadata={"type": "training_prompt", "assistant_id": assistant.id}
    )
    db.add(initial_message)
    db.commit()
    
    return InterviewSessionResponse(
        id=chat_session.id,
        assistant_id=chat_session.assistant_id,
        session_name=chat_session.session_name,
        created_at=chat_session.created_at.isoformat(),
        status="ready",
        trained_prompt=interview_prompt
    )

@router.post("/process-transcription")
async def process_transcription(
    request: TranscriptionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Process live transcription with OpenAI's understanding"""
    
    # Store transcription as user message
    message = ChatMessage(
        session_id=request.session_id,
        content=request.text,
        role="user",
        message_metadata={
            "speaker": request.speaker,
            "timestamp": request.timestamp,
            "type": "transcription"
        }
    )
    
    db.add(message)
    db.commit()
    
    return {"status": "transcription_stored", "message_id": message.id}

@router.post("/generate-ai-response", response_model=AIResponseResponse)
async def generate_ai_response(
    request: AIResponseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate AI response using OpenAI's advanced models with TTS"""
    
    # Get session and messages
    session = db.query(ChatSession).filter(ChatSession.id == request.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Get conversation history
    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == request.session_id
    ).order_by(ChatMessage.created_at).all()
    
    # Prepare context for OpenAI
    context_messages = []
    for msg in messages:
        context_messages.append({
            "role": msg.role,
            "content": msg.content
        })
    
    # Add current question
    context_messages.append({
        "role": "user", 
        "content": f"Interviewer says: {request.question}"
    })
    
    try:
        # Generate response using OpenAI's advanced models
        response = openai.chat.completions.create(
            model="gpt-4o",  # Use GPT-4o for advanced understanding
            messages=context_messages,
            max_tokens=500,
            temperature=0.7
        )
        
        ai_response = response.choices[0].message.content
        
        # Generate TTS audio for the response
        audio_data = None
        try:
            audio_data = await tts_service.generate_interview_response_audio(
                ai_response, 
                voice="alloy"  # Professional voice
            )
        except Exception as e:
            print(f"[TTS] Error generating audio: {e}")
        
        # Store AI response
        ai_message = ChatMessage(
            session_id=request.session_id,
            content=ai_response,
            role="assistant",
            message_metadata={
                "type": "ai_response", 
                "confidence": 0.9,
                "has_audio": audio_data is not None
            }
        )
        db.add(ai_message)
        db.commit()
        
        return AIResponseResponse(
            response=ai_response,
            confidence=0.9,
            context_used=[msg.content for msg in messages[-5:]],  # Last 5 messages
            audio_data=audio_data
        )
        
    except Exception as e:
        print(f"[ERROR] OpenAI response generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"AI response generation failed: {str(e)}")

@router.get("/sessions")
async def get_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's interview sessions"""
    sessions = db.query(ChatSession).filter(ChatSession.user_id == current_user.id).all()
    return [InterviewSessionResponse(
        id=session.id,
        assistant_id=session.assistant_id,
        session_name=session.session_name,
        created_at=session.created_at.isoformat(),
        status="completed",
        trained_prompt=""
    ) for session in sessions]

@router.get("/sessions/{session_id}/messages")
async def get_session_messages(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get messages for a specific session"""
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).order_by(ChatMessage.created_at).all()
    
    return [{
        "id": msg.id,
        "role": msg.role,
        "content": msg.content,
        "metadata": msg.message_metadata,
        "created_at": msg.created_at.isoformat()
    } for msg in messages]
