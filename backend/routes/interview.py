import os
import uuid
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from models.user import User
from models.assistant import Assistant
from models.chat import ChatSession, ChatMessage
from services.chat_service import ChatService
import json

router = APIRouter(prefix="/interview", tags=["interview"])

class InterviewSessionCreate(BaseModel):
    assistant_id: int
    session_name: str = None

class InterviewSessionResponse(BaseModel):
    id: int
    assistant_id: int
    session_name: str
    created_at: str
    status: str
    
    class Config:
        from_attributes = True

class TranscriptionRequest(BaseModel):
    text: str
    speaker: str  # "interviewer" or "interviewee"
    timestamp: str
    session_id: int

class AIResponseRequest(BaseModel):
    session_id: int
    question: str
    context: List[str] = []  # Previous conversation context

class AIResponseResponse(BaseModel):
    response: str
    confidence: float
    context_used: List[str]

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.session_connections: dict = {}  # session_id -> list of websockets

    async def connect(self, websocket: WebSocket, session_id: int = None):
        # Don't call websocket.accept() here - it's already called in the endpoint
        self.active_connections.append(websocket)
        if session_id:
            if session_id not in self.session_connections:
                self.session_connections[session_id] = []
            self.session_connections[session_id].append(websocket)

    def disconnect(self, websocket: WebSocket, session_id: int = None):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        if session_id and session_id in self.session_connections:
            if websocket in self.session_connections[session_id]:
                self.session_connections[session_id].remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast_to_session(self, message: str, session_id: int):
        if session_id in self.session_connections:
            for connection in self.session_connections[session_id]:
                try:
                    await connection.send_text(message)
                except:
                    # Remove dead connections
                    self.session_connections[session_id].remove(connection)

manager = ConnectionManager()

@router.post("/session", response_model=InterviewSessionResponse)
async def create_interview_session(
    session_data: InterviewSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new interview session."""
    
    # Verify assistant exists and belongs to user
    assistant = db.query(Assistant).filter(
        Assistant.id == session_data.assistant_id,
        Assistant.user_id == current_user.id
    ).first()
    
    if not assistant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assistant not found"
        )
    
    # Create chat session for this interview
    chat_session = ChatSession(
        user_id=current_user.id,
        session_name=session_data.session_name or f"Interview with {assistant.name}",
        assistant_id=assistant.id
    )
    
    db.add(chat_session)
    db.commit()
    db.refresh(chat_session)
    
    return InterviewSessionResponse(
        id=chat_session.id,
        assistant_id=assistant.id,
        session_name=chat_session.session_name,
        created_at=chat_session.created_at.isoformat(),
        status="active"
    )

@router.post("/transcribe", response_model=dict)
async def process_transcription(
    transcription: TranscriptionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Process live transcription and store it."""
    
    # Verify session exists and belongs to user
    session = db.query(ChatSession).filter(
        ChatSession.id == transcription.session_id,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Store transcription as a chat message
    message = ChatMessage(
        session_id=session.id,
        content=transcription.text,
        role="user" if transcription.speaker == "interviewee" else "assistant",
        message_metadata={
            "speaker": transcription.speaker,
            "timestamp": transcription.timestamp,
            "type": "transcription"
        }
    )
    
    db.add(message)
    db.commit()
    
    # Broadcast transcription to all connected clients for this session
    await manager.broadcast_to_session(
        json.dumps({
            "type": "transcription",
            "data": {
                "id": message.id,
                "text": transcription.text,
                "speaker": transcription.speaker,
                "timestamp": transcription.timestamp
            }
        }),
        transcription.session_id
    )
    
    return {"status": "success", "message_id": message.id}

@router.post("/response", response_model=AIResponseResponse)
async def generate_ai_response(
    request: AIResponseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate AI response based on conversation context."""
    
    # Verify session exists and belongs to user
    session = db.query(ChatSession).filter(
        ChatSession.id == request.session_id,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Get assistant configuration
    assistant = db.query(Assistant).filter(Assistant.id == session.assistant_id).first()
    if not assistant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assistant not found"
        )
    
    # Get recent conversation context
    recent_messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session.id
    ).order_by(ChatMessage.created_at.desc()).limit(10).all()
    
    # Prepare context for AI
    context_messages = []
    for msg in reversed(recent_messages):
        context_messages.append({
            "role": msg.role,
            "content": msg.content,
            "speaker": msg.message_metadata.get("speaker", "unknown") if msg.message_metadata else "unknown"
        })
    
    # Initialize chat service and generate response
    chat_service = ChatService()
    
    try:
        # Generate AI response using the assistant's configuration
        ai_response = await chat_service.generate_response(
            messages=context_messages,
            assistant_config=assistant.config,
            user_question=request.question
        )
        
        # Store AI response
        response_message = ChatMessage(
            session_id=session.id,
            content=ai_response,
            role="assistant",
            message_metadata={
                "type": "ai_response",
                "confidence": 0.8,  # TODO: Calculate actual confidence
                "context_used": [msg["content"] for msg in context_messages[-3:]]
            }
        )
        
        db.add(response_message)
        db.commit()
        
        # Broadcast AI response to connected clients
        await manager.broadcast_to_session(
            json.dumps({
                "type": "ai_response",
                "data": {
                    "id": response_message.id,
                    "response": ai_response,
                    "confidence": 0.8,
                    "timestamp": response_message.created_at.isoformat()
                }
            }),
            request.session_id
        )
        
        return AIResponseResponse(
            response=ai_response,
            confidence=0.8,
            context_used=[msg["content"] for msg in context_messages[-3:]]
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating AI response: {str(e)}"
        )

@router.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: int, token: str = None):
    """WebSocket endpoint for real-time audio streaming and STT processing."""
    await websocket.accept()
    
    try:
        # Connect to manager
        await manager.connect(websocket, session_id)
        
        # Send connection confirmation
        await websocket.send_text(json.dumps({
            "type": "connection_established",
            "session_id": session_id,
            "status": "connected"
        }))
        
        while True:
            try:
                # Receive audio data (binary) or text messages
                message = await websocket.receive()
                
                if message["type"] == "websocket.receive":
                    if "bytes" in message:
                        # Handle audio data - process with STT
                        audio_data = message["bytes"]
                        await process_audio_chunk(websocket, session_id, audio_data)
                    elif "text" in message:
                        # Handle text messages
                        data = json.loads(message["text"])
                        
                        if data.get("type") == "ping":
                            await websocket.send_text(json.dumps({"type": "pong"}))
                        elif data.get("type") == "transcription":
                            # Handle real-time transcription updates
                            await manager.broadcast_to_session(
                                json.dumps(data),
                                session_id
                            )
                    
            except WebSocketDisconnect:
                break
            except Exception as e:
                print(f"WebSocket error: {e}")
                break
                
    except Exception as e:
        print(f"WebSocket connection error: {e}")
    finally:
        manager.disconnect(websocket, session_id)

async def process_audio_chunk(websocket: WebSocket, session_id: int, audio_data: bytes):
    """Process audio chunk with STT service."""
    try:
        # TODO: Implement STT processing
        # 1. Transcode audio with ffmpeg to PCM
        # 2. Process with Vosk/Whisper/Deepgram
        # 3. Send transcript back to client
        
        # For now, simulate STT processing
        transcript = "Simulated transcript from audio chunk"
        
        # Send transcript back to client
        await websocket.send_text(json.dumps({
            "type": "transcript",
            "text": transcript,
            "is_final": True,
            "session_id": session_id
        }))
        
    except Exception as e:
        print(f"Error processing audio chunk: {e}")

@router.get("/ws-test")
async def websocket_test():
    """Test endpoint to verify WebSocket support."""
    return {"message": "WebSocket support is available", "status": "ok"}

@router.get("/sessions", response_model=List[InterviewSessionResponse])
async def get_interview_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all interview sessions for the current user."""
    
    sessions = db.query(ChatSession).filter(
        ChatSession.user_id == current_user.id,
        ChatSession.assistant_id.isnot(None)  # Only interview sessions
    ).order_by(ChatSession.created_at.desc()).all()
    
    return [
        InterviewSessionResponse(
            id=session.id,
            assistant_id=session.assistant_id,
            session_name=session.session_name,
            created_at=session.created_at.isoformat(),
            status="active"  # TODO: Implement proper status tracking
        )
        for session in sessions
    ]

@router.get("/session/{session_id}/messages")
async def get_session_messages(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all messages for a specific interview session."""
    
    # Verify session belongs to user
    session = db.query(ChatSession).filter(
        ChatSession.id == session_id,
        ChatSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == session_id
    ).order_by(ChatMessage.created_at.asc()).all()
    
    return [
        {
            "id": msg.id,
            "content": msg.content,
            "role": msg.role,
            "speaker": msg.message_metadata.get("speaker", "unknown") if msg.message_metadata else "unknown",
            "timestamp": msg.created_at.isoformat(),
            "type": msg.message_metadata.get("type", "message") if msg.message_metadata else "message"
        }
        for msg in messages
    ]
