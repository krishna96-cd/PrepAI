import json
import re
from typing import Dict, List
import openai
from app.config import settings

class ProjectAnalyzer:
    def __init__(self):
        openai.api_key = settings.openai_api_key
    
    def analyze_project_with_ai(self, project_data: Dict) -> Dict:
        """Analyze project experience using OpenAI GPT."""
        prompt = f"""
        Analyze the following project experience and provide insights in JSON format:
        
        Project Title: {project_data.get('title', '')}
        Company: {project_data.get('company', '')}
        Description: {project_data.get('description', '')}
        Technologies: {project_data.get('technologies', [])}
        Duration: {project_data.get('duration', '')}
        Role: {project_data.get('role', '')}
        
        Please provide a JSON response with the following structure:
        {{
            "key_achievements": ["achievement1", "achievement2", ...],
            "skills_demonstrated": ["skill1", "skill2", ...],
            "complexity_score": number (1-10 scale),
            "impact_summary": "A brief summary of the project's impact and value"
        }}
        
        Focus on:
        - Key technical and business achievements
        - Skills and technologies demonstrated
        - Project complexity (1=simple, 10=very complex)
        - Business impact and value delivered
        """
        
        try:
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a professional project analyst. Analyze project experiences and provide structured insights."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=800
            )
            
            content = response.choices[0].message.content
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                raise Exception("Could not parse AI response as JSON")
                
        except Exception as e:
            raise Exception(f"Error analyzing project with AI: {str(e)}")
    
    def extract_technologies_manually(self, description: str) -> List[str]:
        """Extract technologies mentioned in project description."""
        tech_patterns = [
            r'\b(?:Python|Java|JavaScript|TypeScript|C\+\+|C#|Go|Rust|PHP|Ruby|Swift|Kotlin)\b',
            r'\b(?:React|Angular|Vue|Node\.?js|Express|Django|Flask|Spring|Laravel|FastAPI)\b',
            r'\b(?:AWS|Azure|GCP|Docker|Kubernetes|Jenkins|Git|GitHub|GitLab|CI/CD)\b',
            r'\b(?:SQL|PostgreSQL|MySQL|MongoDB|Redis|Elasticsearch|DynamoDB)\b',
            r'\b(?:Machine Learning|AI|Data Science|Analytics|TensorFlow|PyTorch|Pandas|NumPy)\b',
            r'\b(?:Agile|Scrum|DevOps|Microservices|REST|GraphQL|API|WebSocket)\b',
            r'\b(?:HTML|CSS|Bootstrap|Tailwind|SASS|LESS|Webpack|Babel)\b',
            r'\b(?:Linux|Unix|Windows|macOS|Ubuntu|CentOS)\b'
        ]
        
        technologies = set()
        for pattern in tech_patterns:
            matches = re.findall(pattern, description, re.IGNORECASE)
            technologies.update(matches)
        
        return list(technologies)
    
    def calculate_complexity_score(self, description: str, technologies: List[str]) -> int:
        """Calculate project complexity score based on description and technologies."""
        score = 1
        
        # Technology complexity
        advanced_techs = ['Machine Learning', 'AI', 'Kubernetes', 'Microservices', 'Docker', 'AWS', 'Azure', 'GCP']
        for tech in technologies:
            if any(advanced in tech for advanced in advanced_techs):
                score += 2
        
        # Description complexity indicators
        complexity_indicators = [
            'scalable', 'distributed', 'real-time', 'high-performance', 'optimization',
            'architecture', 'integration', 'automation', 'deployment', 'monitoring',
            'security', 'authentication', 'authorization', 'database design', 'API design'
        ]
        
        for indicator in complexity_indicators:
            if indicator.lower() in description.lower():
                score += 1
        
        return min(score, 10)  # Cap at 10
    
    def generate_impact_summary(self, project_data: Dict) -> str:
        """Generate a basic impact summary as fallback."""
        title = project_data.get('title', 'Project')
        company = project_data.get('company', 'the company')
        role = project_data.get('role', 'team member')
        duration = project_data.get('duration', '')
        
        summary = f"Worked as {role} on {title} at {company}"
        if duration:
            summary += f" for {duration}"
        summary += ". Contributed to project development and delivery."
        
        return summary
