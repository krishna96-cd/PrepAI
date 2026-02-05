import os
import pdb
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from models.user import User
from models.resume import Resume
from services.resume_analyzer import ResumeAnalyzer
import pdb
router = APIRouter(prefix="/resume", tags=["resume"])

class ResumeResponse(BaseModel):
    id: int
    filename: str
    file_type: str
    skills: List[str] = None
    experience_years: int = None
    education: List[dict] = None
    certifications: List[str] = None
    summary: str = None
    created_at: str
    
    class Config:
        from_attributes = True

class ResumeUploadResponse(BaseModel):
    message: str
    resume: ResumeResponse

# Create uploads directory if it doesn't exist
UPLOAD_DIR = "uploads/resumes"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload", response_model=ResumeUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload and analyze a resume."""
    
    # Validate file type
    allowed_types = ['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'text/plain']
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF, DOCX, and TXT files are allowed"
        )
    
    # Generate unique filename
    file_extension = file.filename.split('.')[-1]
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)
    
    try:
        # Save file
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        # Initialize analyzer
        analyzer = ResumeAnalyzer()
        
        # Extract text
        file_type = file_extension
        resume_text = analyzer.extract_text_from_file(file_path, file_type)
        
        # Analyze with AI
        try:
            pdb.set_trace()
            analysis_result = analyzer.analyze_resume_with_ai(resume_text)
            print(f"AI Analysis successful: {analysis_result}")
        except Exception as e:
            print(f"AI Analysis failed, using fallback: {str(e)}")
            # Fallback to manual extraction
            analysis_result = {
                "skills": analyzer.extract_skills_manually(resume_text),
                "experience_years": analyzer.calculate_experience_years(resume_text),
                "education": [],
                "certifications": [],
                "summary": "Resume analysis completed with basic extraction."
            }
        
        # Save to database
        db_resume = Resume(
            user_id=current_user.id,
            filename=file.filename,
            file_path=file_path,
            file_type=file_type,
            raw_text=resume_text,
            skills=analysis_result.get("skills", []),
            experience_years=analysis_result.get("experience_years", 0),
            education=analysis_result.get("education", []),
            certifications=analysis_result.get("certifications", []),
            summary=analysis_result.get("summary", "")
        )
        
        db.add(db_resume)
        db.commit()
        db.refresh(db_resume)
        
        return ResumeUploadResponse(
            message="Resume uploaded and analyzed successfully",
            resume=ResumeResponse(
                id=db_resume.id,
                filename=db_resume.filename,
                file_type=db_resume.file_type,
                skills=db_resume.skills,
                experience_years=db_resume.experience_years,
                education=db_resume.education,
                certifications=db_resume.certifications,
                summary=db_resume.summary,
                created_at=db_resume.created_at.isoformat()
            )
        )
        
    except Exception as e:
        # Clean up file if analysis fails
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing resume: {str(e)}"
        )

@router.get("/", response_model=List[ResumeResponse])
def get_user_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all resumes for the current user."""
    resumes = db.query(Resume).filter(Resume.user_id == current_user.id).all()
    return [
        ResumeResponse(
            id=resume.id,
            filename=resume.filename,
            file_type=resume.file_type,
            skills=resume.skills,
            experience_years=resume.experience_years,
            education=resume.education,
            certifications=resume.certifications,
            summary=resume.summary,
            created_at=resume.created_at.isoformat()
        )
        for resume in resumes
    ]

@router.get("/{resume_id}", response_model=ResumeResponse)
def get_resume(
    resume_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific resume by ID."""
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id
    ).first()
    
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found"
        )
    
    return ResumeResponse(
        id=resume.id,
        filename=resume.filename,
        file_type=resume.file_type,
        skills=resume.skills,
        experience_years=resume.experience_years,
        education=resume.education,
        certifications=resume.certifications,
        summary=resume.summary,
        created_at=resume.created_at.isoformat()
    )
