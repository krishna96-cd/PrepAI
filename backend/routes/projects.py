from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from models.user import User
from models.project import Project
from services.project_analyzer import ProjectAnalyzer

router = APIRouter(prefix="/projects", tags=["projects"])

class ProjectCreate(BaseModel):
    title: str
    company: str
    description: str
    technologies: List[str] = []
    duration: str = None
    role: str = None

class ProjectResponse(BaseModel):
    id: int
    title: str
    company: str
    description: str
    technologies: List[str] = []
    duration: str = None
    role: str = None
    key_achievements: List[str] = []
    skills_demonstrated: List[str] = []
    complexity_score: int = None
    impact_summary: str = None
    created_at: str
    
    class Config:
        from_attributes = True

class ProjectCreateResponse(BaseModel):
    message: str
    project: ProjectResponse

@router.post("/", response_model=ProjectCreateResponse)
def create_project(
    project: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create and analyze a new project experience."""
    
    # Initialize analyzer
    analyzer = ProjectAnalyzer()
    
    # Prepare project data for analysis
    project_data = {
        "title": project.title,
        "company": project.company,
        "description": project.description,
        "technologies": project.technologies,
        "duration": project.duration,
        "role": project.role
    }
    
    # Analyze with AI
    try:
        analysis_result = analyzer.analyze_project_with_ai(project_data)
    except Exception as e:
        # Fallback to manual analysis
        analysis_result = {
            "key_achievements": [],
            "skills_demonstrated": analyzer.extract_technologies_manually(project.description),
            "complexity_score": analyzer.calculate_complexity_score(project.description, project.technologies),
            "impact_summary": analyzer.generate_impact_summary(project_data)
        }
    
    # Create project in database
    db_project = Project(
        user_id=current_user.id,
        title=project.title,
        company=project.company,
        description=project.description,
        technologies=project.technologies,
        duration=project.duration,
        role=project.role,
        key_achievements=analysis_result.get("key_achievements", []),
        skills_demonstrated=analysis_result.get("skills_demonstrated", []),
        complexity_score=analysis_result.get("complexity_score", 1),
        impact_summary=analysis_result.get("impact_summary", "")
    )
    
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    
    return ProjectCreateResponse(
        message="Project experience added and analyzed successfully",
        project=ProjectResponse(
            id=db_project.id,
            title=db_project.title,
            company=db_project.company,
            description=db_project.description,
            technologies=db_project.technologies,
            duration=db_project.duration,
            role=db_project.role,
            key_achievements=db_project.key_achievements,
            skills_demonstrated=db_project.skills_demonstrated,
            complexity_score=db_project.complexity_score,
            impact_summary=db_project.impact_summary,
            created_at=db_project.created_at.isoformat()
        )
    )

@router.get("/", response_model=List[ProjectResponse])
def get_user_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all projects for the current user."""
    projects = db.query(Project).filter(Project.user_id == current_user.id).all()
    return [
        ProjectResponse(
            id=project.id,
            title=project.title,
            company=project.company,
            description=project.description,
            technologies=project.technologies,
            duration=project.duration,
            role=project.role,
            key_achievements=project.key_achievements,
            skills_demonstrated=project.skills_demonstrated,
            complexity_score=project.complexity_score,
            impact_summary=project.impact_summary,
            created_at=project.created_at.isoformat()
        )
        for project in projects
    ]

@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific project by ID."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id
    ).first()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    return ProjectResponse(
        id=project.id,
        title=project.title,
        company=project.company,
        description=project.description,
        technologies=project.technologies,
        duration=project.duration,
        role=project.role,
        key_achievements=project.key_achievements,
        skills_demonstrated=project.skills_demonstrated,
        complexity_score=project.complexity_score,
        impact_summary=project.impact_summary,
        created_at=project.created_at.isoformat()
    )

@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update an existing project."""
    db_project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id
    ).first()
    
    if not db_project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Update project fields
    db_project.title = project.title
    db_project.company = project.company
    db_project.description = project.description
    db_project.technologies = project.technologies
    db_project.duration = project.duration
    db_project.role = project.role
    
    # Re-analyze with updated data
    analyzer = ProjectAnalyzer()
    project_data = {
        "title": project.title,
        "company": project.company,
        "description": project.description,
        "technologies": project.technologies,
        "duration": project.duration,
        "role": project.role
    }
    
    try:
        analysis_result = analyzer.analyze_project_with_ai(project_data)
        db_project.key_achievements = analysis_result.get("key_achievements", [])
        db_project.skills_demonstrated = analysis_result.get("skills_demonstrated", [])
        db_project.complexity_score = analysis_result.get("complexity_score", 1)
        db_project.impact_summary = analysis_result.get("impact_summary", "")
    except Exception:
        # Keep existing analysis if re-analysis fails
        pass
    
    db.commit()
    db.refresh(db_project)
    
    return ProjectResponse(
        id=db_project.id,
        title=db_project.title,
        company=db_project.company,
        description=db_project.description,
        technologies=db_project.technologies,
        duration=db_project.duration,
        role=db_project.role,
        key_achievements=db_project.key_achievements,
        skills_demonstrated=db_project.skills_demonstrated,
        complexity_score=db_project.complexity_score,
        impact_summary=db_project.impact_summary,
        created_at=db_project.created_at.isoformat()
    )

@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a project."""
    project = db.query(Project).filter(
        Project.id == project_id,
        Project.user_id == current_user.id
    ).first()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    db.delete(project)
    db.commit()
    
    return {"message": "Project deleted successfully"}
