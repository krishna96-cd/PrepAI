import json
import pdb
from typing import Dict, List, Optional
import openai
from app.config import settings
from app.database import get_db
from models.user import User
from models.resume import Resume
from models.project import Project

class ChatService:
    def __init__(self):
        openai.api_key = settings.openai_api_key
    
    def get_user_context(self, user: User, db) -> Dict:
        """Get user's resume and project context for personalized responses."""
        context = {
            "user_name": user.full_name or user.username,
            "resume_summary": "",
            "skills": [],
            "experience_years": 0,
            "projects": []
        }
        
        # Get latest resume
        latest_resume = db.query(Resume).filter(
            Resume.user_id == user.id
        ).order_by(Resume.created_at.desc()).first()
        
        if latest_resume:
            context["resume_summary"] = latest_resume.summary or ""
            context["skills"] = latest_resume.skills or []
            context["experience_years"] = latest_resume.experience_years or 0
        
        # Get user's projects
        projects = db.query(Project).filter(Project.user_id == user.id).all()
        for project in projects:
            context["projects"].append({
                "title": project.title,
                "company": project.company,
                "description": project.description,
                "technologies": project.technologies,
                "key_achievements": project.key_achievements,
                "complexity_score": project.complexity_score
            })
        
        return context
    
    def generate_interview_response(self, question: str, user_context: Dict, chat_history: List[Dict] = None) -> str:
        """Generate personalized interview response using GPT."""
        
        # Build context prompt
        pdb.set_trace()
        context_prompt = self._build_context_prompt(user_context)
        
        # Build conversation history
        history_prompt = ""
        if chat_history:
            history_prompt = "\n\nPrevious conversation:\n"
            for msg in chat_history[-5:]:  # Last 5 messages for context
                role = "Interviewer" if msg["role"] == "user" else "You"
                history_prompt += f"{role}: {msg['content']}\n"
        
        prompt = f"""
        You are an AI interview coach helping a candidate prepare for technical interviews. 
        Provide personalized, detailed, and practical responses based on the candidate's background.
        
        {context_prompt}
        
        {history_prompt}
        
        Current Interview Question: {question}
        
        Please provide a comprehensive response that:
        1. Directly addresses the question
        2. Incorporates relevant experience from their background
        3. Provides specific examples and technical details
        4. Shows confidence and expertise
        5. Is conversational and natural (not robotic)
        6. Includes follow-up points or related topics they might be asked
        
        Keep the response detailed but not overwhelming (2-3 paragraphs).
        """
        
        try:
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are an expert interview coach with deep technical knowledge. Help candidates give their best answers by providing personalized, detailed responses that showcase their experience and skills."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=800
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            return f"I apologize, but I'm having trouble generating a response right now. Please try again. Error: {str(e)}"
    
    def _build_context_prompt(self, user_context: Dict) -> str:
        """Build context prompt from user's background."""
        prompt = f"""
        Candidate Background:
        - Name: {user_context['user_name']}
        - Experience: {user_context['experience_years']} years
        - Skills: {', '.join(user_context['skills'][:10]) if user_context['skills'] else 'Not specified'}
        """
        
        if user_context['resume_summary']:
            prompt += f"\n- Professional Summary: {user_context['resume_summary']}"
        
        if user_context['projects']:
            prompt += "\n- Recent Projects:\n"
            for project in user_context['projects'][:3]:  # Top 3 projects
                prompt += f"  * {project['title']} at {project['company']}: {project['description'][:100]}...\n"
                if project['technologies']:
                    prompt += f"    Technologies: {', '.join(project['technologies'][:5])}\n"
        
        return prompt
    
    def generate_follow_up_questions(self, topic: str, user_context: Dict) -> List[str]:
        """Generate relevant follow-up questions for a topic."""
        prompt = f"""
        Based on the candidate's background, generate 3-5 relevant follow-up interview questions about: {topic}
        
        Candidate Background:
        - Skills: {', '.join(user_context['skills'][:10]) if user_context['skills'] else 'Not specified'}
        - Experience: {user_context['experience_years']} years
        
        Generate questions that:
        1. Test their specific skills and experience
        2. Are appropriate for their level
        3. Are commonly asked in technical interviews
        4. Build upon their project experience
        """
        
        try:
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are an expert technical interviewer. Generate relevant, challenging questions based on the candidate's background."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.8,
                max_tokens=400
            )
            
            # Parse questions from response
            content = response.choices[0].message.content.strip()
            questions = [q.strip() for q in content.split('\n') if q.strip() and ('?' in q or q.startswith(('1.', '2.', '3.', '4.', '5.')))]
            return questions[:5]  # Return max 5 questions
            
        except Exception as e:
            return [
                f"Can you elaborate more on your experience with {topic}?",
                f"What challenges did you face while working with {topic}?",
                f"How would you approach a problem related to {topic}?"
            ]
