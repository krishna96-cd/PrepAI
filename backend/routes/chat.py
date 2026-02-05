from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from models.user import User
from models.chat import ChatSession, ChatMessage
from services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])

class ChatMessageCreate(BaseModel):
    content: str
    is_voice: bool = False
    session_id: Optional[int] = None

class ChatMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    is_voice: bool
    created_at: str
    
    class Config:
        from_attributes = True

class ChatSessionResponse(BaseModel):
    id: int
    session_name: str
    is_active: bool
    created_at: str
    message_count: int
    
    class Config:
        from_attributes = True

class ChatResponse(BaseModel):
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
    session: ChatSessionResponse

@router.post("/sessions", response_model=ChatSessionResponse)
def create_chat_session(
    session_name: str = "New Interview Session",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new chat session."""
    db_session = ChatSession(
        user_id=current_user.id,
        session_name=session_name
    )
    
    db.add(db_session)
    db.commit()
    db.refresh(db_session)
    
    return ChatSessionResponse(
        id=db_session.id,
        session_name=db_session.session_name,
        is_active=db_session.is_active,
        created_at=db_session.created_at.isoformat(),
        message_count=0
    )

@router.get("/sessions", response_model=List[ChatSessionResponse])
def get_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all chat sessions for the current user."""
    sessions = db.query(ChatSession).filter(
        ChatSession.user_id == current_user.id,
        ChatSession.is_active == True
    ).order_by(ChatSession.created_at.desc()).all()
    
    result = []
    for session in sessions:
        message_count = db.query(ChatMessage).filter(
            ChatMessage.session_id == session.id
        ).count()
        
        result.append(ChatSessionResponse(
            id=session.id,
            session_name=session.session_name,
            is_active=session.is_active,
            created_at=session.created_at.isoformat(),
            message_count=message_count
        ))
    
    return result

@router.get("/sessions/{session_id}/messages", response_model=List[ChatMessageResponse])
def get_session_messages(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all messages in a chat session."""
    # Verify session belongs to user
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    
    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).order_by(ChatMessage.created_at.asc()).all()
    
    return [
        ChatMessageResponse(
            id=msg.id,
            role=msg.role,
            content=msg.content,
            is_voice=msg.is_voice,
            created_at=msg.created_at.isoformat()
        )
        for msg in messages
    ]

@router.post("/message", response_model=ChatResponse)
def send_message(
    message: ChatMessageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send a message and get AI response."""
    
    # Get or create session
    if message.session_id:
        session = db.query(ChatSession).filter(
            ChatSession.id == message.session_id,
            ChatSession.user_id == current_user.id
        ).first()
        
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found"
            )
    else:
        # Create new session
        session = ChatSession(
            user_id=current_user.id,
            session_name="Interview Session"
        )
        db.add(session)
        db.commit()
        db.refresh(session)
    
    # Save user message
    user_message = ChatMessage(
        session_id=session.id,
        role="user",
        content=message.content,
        is_voice=message.is_voice
    )
    db.add(user_message)
    db.commit()
    db.refresh(user_message)
    
    # Get chat history for context
    chat_history = db.query(ChatMessage).filter(
        ChatMessage.session_id == session.id
    ).order_by(ChatMessage.created_at.desc()).limit(10).all()
    
    # Convert to format expected by chat service
    history = [
        {"role": msg.role, "content": msg.content}
        for msg in reversed(chat_history[:-1])  # Exclude the message we just added
    ]
    
    # Generate AI response
    chat_service = ChatService()
    user_context = chat_service.get_user_context(current_user, db)
    ai_response = chat_service.generate_interview_response(
        message.content, 
        user_context, 
        history
    )
    
    # Save AI response
    assistant_message = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=ai_response,
        is_voice=False
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)
    
    # Get updated message count
    message_count = db.query(ChatMessage).filter(
        ChatMessage.session_id == session.id
    ).count()
    
    return ChatResponse(
        user_message=ChatMessageResponse(
            id=user_message.id,
            role=user_message.role,
            content=user_message.content,
            is_voice=user_message.is_voice,
            created_at=user_message.created_at.isoformat()
        ),
        assistant_message=ChatMessageResponse(
            id=assistant_message.id,
            role=assistant_message.role,
            content=assistant_message.content,
            is_voice=assistant_message.is_voice,
            created_at=assistant_message.created_at.isoformat()
        ),
        session=ChatSessionResponse(
            id=session.id,
            session_name=session.session_name,
            is_active=session.is_active,
            created_at=session.created_at.isoformat(),
            message_count=message_count
        )
    )

@router.get("/follow-up/{topic}")
def get_follow_up_questions(
    topic: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get follow-up questions for a specific topic."""
    chat_service = ChatService()
    user_context = chat_service.get_user_context(current_user, db)
    questions = chat_service.generate_follow_up_questions(topic, user_context)
    
    return {"topic": topic, "questions": questions}

@router.delete("/sessions/{session_id}")
def delete_chat_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a chat session."""
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found"
        )
    
    # Delete all messages in the session
    db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
    
    # Delete the session
    db.delete(session)
    db.commit()
    
    return {"message": "Chat session deleted successfully"}
