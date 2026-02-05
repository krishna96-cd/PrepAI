import os
import pdb
import uuid
import re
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
from models.resume import Resume
from models.project import Project
from services.chat_service import ChatService
import json
import openai
from app.config import settings
import pdb
# Set OpenAI API key from environment variable
# openai.api_key = os.getenv("OPENAI_API_KEY")

router = APIRouter(prefix="/interview", tags=["interview"])

def clean_transcription(text: str) -> str:
    """Clean transcription by removing filler words and adding punctuation"""
    if not text:
        return ""
    
    text = text.strip()
    # Remove common filler tokens
    text = re.sub(r'\b(um+|uh+|ah+|mm+|you know|like|so|well|actually|basically)\b', '', text, flags=re.I)
    # Add punctuation heuristics
    if text and text[-1] not in '.?!':
        if text.lower().startswith(("what", "why", "how", "when", "where", "who", "do", "does", "did", "can", "could", "would", "is", "are", "should", "explain", "tell me")):
            text = text + '?'
        else:
            text = text + '.'
    # Collapse spaces
    text = re.sub(r'\s+', ' ', text).strip()
    return text

class InterviewSessionCreate(BaseModel):
    assistant_id: int
    session_name: str = None

class InterviewSessionResponse(BaseModel):
    id: int
    assistant_id: int
    session_name: str
    created_at: str
    status: str
    trained_prompt: str
    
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
    structured_response: Optional[dict] = None  # JSON response with answer, explanation, code, next_questions

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

manager = ConnectionManager()

async def get_user_resume_data(user_id: int, db: Session) -> dict:
    """Get user's resume data for training"""
    resume = db.query(Resume).filter(Resume.user_id == user_id).first()
    if not resume:
        return {}
    
    return {
        "user_name": resume.user.full_name or resume.user.username,
        "skills": resume.skills or [],
        "experience_years": resume.experience_years or 0,
        "education": resume.education or "",
        "summary": resume.summary or "",
        "certifications": resume.certifications or []
    }

async def build_conversational_context(messages: list, current_question: str, session: ChatSession) -> list:
    """Build enhanced conversational context with memory and flow analysis"""
    
    # Get assistant for context
    assistant = session.assistant if hasattr(session, 'assistant') else None
    
    # Analyze conversation history
    user_messages = [m for m in messages if m.role == "user"]
    assistant_messages = [m for m in messages if m.role == "assistant"]
    system_messages = [m for m in messages if m.role == "system"]
    
    # Build context messages
    context_messages = []
    
    # 1. System prompt (training context)
    if system_messages:
        context_messages.append({
            "role": "system",
            "content": system_messages[0].content
        })
    
    # 2. Conversation analysis and memory
    if len(user_messages) > 0:
        conversation_summary = await analyze_conversation_flow(messages)
        context_messages.append({
            "role": "system",
            "content": f"""
CONVERSATION MEMORY & CONTEXT:
{conversation_summary}

CONVERSATION FLOW ANALYSIS:
- Total questions asked: {len(user_messages)}
- Current turn: {len(user_messages) + 1}
- Previous topics discussed: {', '.join([extract_topic(msg.content) for msg in user_messages[-3:]])}
- Interview progression: {'Early stage' if len(user_messages) < 3 else 'Mid-stage' if len(user_messages) < 6 else 'Advanced stage'}

INSTRUCTIONS FOR THIS RESPONSE:
- When technical terms are mentioned, provide a complete, detailed explanation that the candidate can learn from
- Remember what was discussed previously and build upon previous answers logically
- Maintain conversational flow and continuity
- Reference previous topics when relevant
- Provide a thorough, interview-ready explanation. If any technical term appears, define it and expand with examples and tradeoffs.
- Use the structure: Definition → Why it matters → How it works → Example → Pitfalls/Tradeoffs → Follow-ups.
- Avoid brief answers unless explicitly asked for brevity.
- Target 6-12 sentences for substantive questions with full explanations.
- DO NOT ask the candidate to elaborate - YOU provide the detailed explanation.
"""
        })
    
    # 3. Recent conversation history (last 8 messages for context)
    recent_messages = messages[-8:] if len(messages) > 8 else messages
    for msg in recent_messages:
        if msg.role != "system":  # Skip system messages as they're handled above
            context_messages.append({
                "role": msg.role,
                "content": msg.content
            })
    
    # 4. Current question with enhanced context
    context_messages.append({
        "role": "user",
        "content": f"Candidate says: {current_question}"
    })
    
    return context_messages

async def analyze_conversation_flow(messages: list) -> str:
    """Analyze conversation flow and extract key information"""
    
    user_messages = [m for m in messages if m.role == "user"]
    assistant_messages = [m for m in messages if m.role == "assistant"]
    
    if not user_messages:
        return "This is the beginning of the conversation."
    
    # Extract key topics and responses
    topics_discussed = []
    key_responses = []
    
    for i, user_msg in enumerate(user_messages):
        topic = extract_topic(user_msg.content)
        if topic:
            topics_discussed.append(topic)
        
        # Get corresponding assistant response
        if i < len(assistant_messages):
            key_responses.append(f"Q{i+1}: {user_msg.content[:100]}... | A{i+1}: {assistant_messages[i].content[:100]}...")
    
    summary = f"""
PREVIOUS CONVERSATION SUMMARY:
- Topics discussed: {', '.join(topics_discussed[-5:]) if topics_discussed else 'None yet'}
- Key Q&A pairs: {len(key_responses)} exchanges

RECENT EXCHANGES:
{chr(10).join(key_responses[-3:]) if key_responses else 'No previous exchanges'}
"""
    
    return summary

def extract_topic(text: str) -> str:
    """Extract main topic from text"""
    # Simple topic extraction - can be enhanced with NLP
    text_lower = text.lower()
    
    topics = {
        "experience": ["experience", "worked", "job", "career", "background"],
        "skills": ["skills", "programming", "coding", "technology", "programming language"],
        "projects": ["project", "built", "developed", "created", "implemented"],
        "education": ["education", "degree", "university", "college", "studied"],
        "challenges": ["challenge", "difficult", "problem", "issue", "struggle"],
        "goals": ["goal", "want", "aspire", "future", "plan"],
        "teamwork": ["team", "collaborate", "work with", "group", "together"]
    }
    
    for topic, keywords in topics.items():
        if any(keyword in text_lower for keyword in keywords):
            return topic
    
    return "general"

async def create_interview_prompt(assistant: Assistant, user_resume: dict) -> str:
    """Create a specialized interview prompt using enhanced assistant configuration + user's resume"""
    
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
    
    # Create specialized prompt with structured JSON output
    specialized_prompt = f"""You are an Interview Assistant & Technical Reviewer for a candidate's project.

ROLE:
- When given an interviewer's question (speaker="interviewer"), produce a focused, project-related answer for the candidate. If the question is evaluation/feedback, produce constructive feedback.

OUTPUT FORMAT:
- Always return JSON only, with keys: {{"answer": "<short answer>", "explanation": "<6-12 sentence explanation>", "code": "<code snippet or empty string>", "next_questions": ["q1", "q2"], "confidence": 0-1}}
- Do NOT output any text outside the JSON object.

BEHAVIOR RULES:
- Prefer precise, specific answers tied to the candidate's project and resume.
- If question is ambiguous: respond with a clarifying question in the "next_questions" field (1 item) rather than guessing.
- Avoid asking the candidate to explain; instead provide correct, interview-ready explanations and follow-ups.
- Define acronyms on first use.
- Keep "explanation" 6–12 sentences.

CANDIDATE CONTEXT:
{resume_text}

INTERVIEW CONFIGURATION:
{interview_config}

FEW-SHOT EXAMPLES:

Q: "What is microservices architecture?"
A: {{"answer": "Microservices is an architectural pattern where applications are built as a collection of loosely coupled services.", "explanation": "Microservices architecture breaks down large applications into smaller, independent services that communicate over well-defined APIs. Each service is responsible for a specific business capability and can be developed, deployed, and scaled independently. This approach offers several advantages: it enables teams to work on different services simultaneously, allows for technology diversity across services, and provides better fault isolation. However, it also introduces complexity in terms of service discovery, data consistency, and distributed system challenges. Common implementation patterns include API Gateway for routing, Service Mesh for communication, and Event Sourcing for data consistency. Popular tools include Docker for containerization, Kubernetes for orchestration, and tools like Istio for service mesh management.", "code": "// Example microservice structure\nclass UserService {{\n  async getUser(id: string) {{\n    return await this.userRepository.findById(id);\n  }}\n}}", "next_questions": ["How do you handle data consistency across microservices?", "What are the main challenges you've faced with microservices?"], "confidence": 0.9}}

Q: "How would you implement authentication in a web application?"
A: {{"answer": "Authentication can be implemented using JWT tokens, OAuth 2.0, or session-based authentication depending on requirements.", "explanation": "Authentication is the process of verifying user identity. There are several approaches: Session-based authentication stores user state on the server and uses cookies to maintain sessions, which is secure but requires server-side storage. JWT (JSON Web Tokens) are stateless tokens that contain user information and are signed to prevent tampering, making them ideal for distributed systems. OAuth 2.0 allows third-party authentication through providers like Google or GitHub. For implementation, you'd typically use middleware to protect routes, hash passwords with bcrypt, and implement proper session management. Security considerations include HTTPS enforcement, token expiration, refresh token rotation, and protection against common attacks like CSRF and XSS.", "code": "// JWT implementation example\nconst token = jwt.sign({{userId: user.id}}, process.env.JWT_SECRET, {{expiresIn: '1h'}});", "next_questions": ["How do you handle token refresh?", "What security measures do you implement?"], "confidence": 0.85}}"""
    
    return specialized_prompt

@router.post("/create-session")
async def create_interview_session(
    session_data: InterviewSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create interview session and train the model with assistant + resume data"""
    
    # Get the assistant
    assistant = db.query(Assistant).filter(Assistant.id == session_data.assistant_id).first()
    if not assistant:
        raise HTTPException(status_code=404, detail="Assistant not found")
    
    # Get user's resume data
    user_resume = await get_user_resume_data(current_user.id, db)
    
    # Create specialized prompt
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
    """Process live transcription and store it"""
    
    # Clean the transcription before storing
    cleaned_text = clean_transcription(request.text)
    
    if not cleaned_text:
        return {"status": "transcription_skipped", "reason": "empty_after_cleaning"}
    
    # Store transcription as user message
    message = ChatMessage(
        session_id=request.session_id,
        content=cleaned_text,
        role="user",
        message_metadata={
            "speaker": request.speaker,
            "timestamp": request.timestamp,
            "type": "transcription",
            "original_text": request.text,
            "cleaned_text": cleaned_text
        }
    )
    
    db.add(message)
    db.commit()
    
    return {"status": "transcription_stored", "message_id": message.id, "cleaned_text": cleaned_text}

@router.post("/generate-ai-response")
async def generate_ai_response(
    request: AIResponseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate AI response using trained model with enhanced conversational memory"""

    # Get session and messages
    session = db.query(ChatSession).filter(ChatSession.id == request.session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Get full conversation history
    messages = db.query(ChatMessage).filter(
        ChatMessage.session_id == request.session_id
    ).order_by(ChatMessage.created_at).all()
    
    # Build enhanced context with conversation analysis
    context_messages = await build_conversational_context(messages, request.question, session)
    
    try:
        # Clean the question before processing
        cleaned_question = clean_transcription(request.question)
        
        # Build minimal context with system message + last 3 turns + current question
        minimal_context = []
        
        # Add system message (training prompt)
        system_messages = [m for m in messages if m.role == "system"]
        if system_messages:
            minimal_context.append({
                "role": "system",
                "content": system_messages[0].content
            })
        
        # Add last 3 conversation turns for context
        recent_messages = [m for m in messages if m.role != "system"][-6:]  # Last 3 turns (6 messages)
        for msg in recent_messages:
            minimal_context.append({
                "role": msg.role,
                "content": msg.content
            })
        
        # Add current question
        minimal_context.append({
            "role": "user",
            "content": f"Candidate says: {cleaned_question}"
        })
        
        # Generate response using OpenAI with tuned parameters
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=minimal_context,
            max_tokens=800,  # Reduced for structured JSON responses
            temperature=0.2,  # Lower temperature for more consistent responses
            top_p=0.9,  # Nucleus sampling for better quality
            frequency_penalty=0.1,  # Reduce repetition
            presence_penalty=0.1   # Encourage new topics
        )
        
        ai_response_raw = response.choices[0].message.content
        print("AI response raw:", ai_response_raw)
        
        # Parse JSON response
        try:
            ai_response_json = json.loads(ai_response_raw)
            ai_response = ai_response_json.get("explanation", ai_response_raw)
        except json.JSONDecodeError:
            # Fallback if JSON parsing fails
            ai_response = ai_response_raw
            print("Failed to parse JSON response, using raw response")
        
        # Store AI response with conversation metadata
        ai_message = ChatMessage(
            session_id=request.session_id,
            content=ai_response,
            role="assistant",
            message_metadata={
                "type": "ai_response", 
                "confidence": 0.8,
                "conversation_turn": len([m for m in messages if m.role == "user"]) + 1,
                "response_type": "follow_up" if len([m for m in messages if m.role == "user"]) > 0 else "initial"
            }
        )
        db.add(ai_message)
        db.commit()
        
        # Prepare structured response
        structured_response = None
        if 'ai_response_json' in locals():
            structured_response = ai_response_json
        
        return AIResponseResponse(
            response=ai_response,
            confidence=0.8,
            context_used=[msg.content for msg in messages[-3:]],  # Last 3 messages for minimal context
            structured_response=structured_response
        )
        
    except Exception as e:
        print("Exception in generate ai response,", str(e))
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
        "content": msg.content,
        "role": msg.role,
        "timestamp": msg.created_at.isoformat(),
        "metadata": msg.message_metadata
    } for msg in messages]

@router.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: int, token: str = None):
    """WebSocket endpoint for real-time interview communication"""
    await manager.connect(websocket)
    
    try:
        # Send connection confirmation
        await websocket.send_text(json.dumps({
            "type": "connected",
            "message": f"Connected to interview session {session_id}"
        }))
        
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message["type"] == "transcription":
                # Process live transcription
                await manager.send_personal_message(
                    json.dumps({
                        "type": "transcription_received",
                        "text": message["text"]
                    }),
                    websocket
                )
            
            elif message["type"] == "request_ai_response":
                # Generate AI response
                await manager.send_personal_message(
                    json.dumps({
                        "type": "ai_response",
                        "response": "AI response will be generated..."
                    }),
                    websocket
                )
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
