import re
import json
from typing import Dict, List, Optional
import PyPDF2
from docx import Document
import openai
from app.config import settings

class ResumeAnalyzer:
    def __init__(self):
        openai.api_key = settings.openai_api_key
    
    def extract_text_from_file(self, file_path: str, file_type: str) -> str:
        """Extract text from uploaded resume file."""
        try:
            if file_type.lower() == 'pdf':
                return self._extract_from_pdf(file_path)
            elif file_type.lower() in ['docx', 'doc']:
                return self._extract_from_docx(file_path)
            elif file_type.lower() == 'txt':
                return self._extract_from_txt(file_path)
            else:
                raise ValueError(f"Unsupported file type: {file_type}")
        except Exception as e:
            raise Exception(f"Error extracting text from file: {str(e)}")
    
    def _extract_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF file."""
        text = ""
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
        return text
    
    def _extract_from_docx(self, file_path: str) -> str:
        """Extract text from DOCX file."""
        doc = Document(file_path)
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text
    
    def _extract_from_txt(self, file_path: str) -> str:
        """Extract text from TXT file."""
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read()
    
    def analyze_resume_with_ai(self, resume_text: str) -> Dict:
        """Analyze resume using OpenAI GPT."""
        # Check if OpenAI API key is available
        if not settings.openai_api_key:
            raise Exception("OpenAI API key not configured")
            
        prompt = f"""
        Analyze the following resume and extract key information in JSON format:
        
        Resume Text:
        {resume_text}
        
        Please provide a JSON response with the following structure:
        {{
            "skills": ["skill1", "skill2", ...],
            "experience_years": number,
            "education": [
                {{
                    "degree": "degree name",
                    "institution": "institution name",
                    "year": "graduation year"
                }}
            ],
            "certifications": ["cert1", "cert2", ...],
            "summary": "A brief professional summary of the candidate"
        }}
        
        Focus on:
        - Technical skills and programming languages
        - Years of professional experience
        - Educational background
        - Professional certifications
        - Create a compelling professional summary
        """
        
        try:
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a professional resume analyzer. Extract information accurately and provide structured JSON responses."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1000
            )
            
            content = response.choices[0].message.content
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                raise Exception("Could not parse AI response as JSON")
                
        except Exception as e:
            print(f"OpenAI API Error: {str(e)}")
            raise Exception(f"Error analyzing resume with AI: {str(e)}")
    
    def extract_skills_manually(self, resume_text: str) -> List[str]:
        """Extract skills using pattern matching as fallback."""
        # Common technical skills patterns
        skill_patterns = [
            r'\b(?:Python|Java|JavaScript|C\+\+|C#|Go|Rust|PHP|Ruby|Swift|Kotlin)\b',
            r'\b(?:React|Angular|Vue|Node\.?js|Express|Django|Flask|Spring|Laravel)\b',
            r'\b(?:AWS|Azure|GCP|Docker|Kubernetes|Jenkins|Git|GitHub|GitLab)\b',
            r'\b(?:SQL|PostgreSQL|MySQL|MongoDB|Redis|Elasticsearch)\b',
            r'\b(?:Machine Learning|AI|Data Science|Analytics|Statistics)\b',
            r'\b(?:Agile|Scrum|DevOps|CI/CD|Microservices|REST|GraphQL)\b'
        ]
        
        skills = set()
        for pattern in skill_patterns:
            matches = re.findall(pattern, resume_text, re.IGNORECASE)
            skills.update(matches)
        
        return list(skills)
    
    def calculate_experience_years(self, resume_text: str) -> int:
        """Calculate years of experience from resume text."""
        # Look for date patterns and experience indicators
        year_pattern = r'\b(20\d{2})\b'
        years = re.findall(year_pattern, resume_text)
        
        if years:
            years = [int(year) for year in years]
            current_year = 2024
            # Simple calculation - could be improved
            return max(0, current_year - min(years))
        
        return 0
