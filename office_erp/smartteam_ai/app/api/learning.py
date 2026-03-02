from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from app.database import get_db
from app.services import internal_learning_service

router = APIRouter(prefix="/learning", tags=["Internal Learning Engine"])


# --- Schemas ---

class ActivityLogCreate(BaseModel):
    staff_id: int
    activity_type: str
    description: str | None = None


class ActivityLogResponse(BaseModel):
    id: int
    staff_id: int
    activity_type: str
    description: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class SkillGap(BaseModel):
    skill_area: str
    score: int
    severity: str


class SuggestedModule(BaseModel):
    id: int
    title: str
    source_type: str


class TrainingRecommendation(BaseModel):
    skill_area: str
    gap_severity: str
    gap_score: int
    suggested_modules: list[SuggestedModule]
    recommendation: str


class StaffAnalysis(BaseModel):
    staff_id: int
    period_days: int
    total_activities: int
    activity_breakdown: dict[str, int]
    skill_scores: dict[str, int]


# --- Routes ---

@router.post("/activity", response_model=ActivityLogResponse, status_code=201)
def log_activity(payload: ActivityLogCreate, db: Session = Depends(get_db)):
    """Log a staff activity event (task completed, exam failed, etc.)."""
    return internal_learning_service.log_activity(
        db=db,
        staff_id=payload.staff_id,
        activity_type=payload.activity_type,
        description=payload.description,
    )


@router.get("/analyze/{staff_id}", response_model=StaffAnalysis)
def analyze_staff(
    staff_id: int,
    days: int = Query(30, ge=1, le=365, description="Analysis period in days"),
    db: Session = Depends(get_db),
):
    """Analyze a staff member's activity patterns."""
    return internal_learning_service.analyze_staff_activity(db, staff_id, days)


@router.get("/skill-gaps/{staff_id}", response_model=list[SkillGap])
def get_skill_gaps(
    staff_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Detect skill gaps for a staff member."""
    return internal_learning_service.detect_skill_gap(db, staff_id, days)


@router.get("/recommendations/{staff_id}", response_model=list[TrainingRecommendation])
def get_recommendations(
    staff_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Generate training recommendations based on skill gaps."""
    return internal_learning_service.generate_training_recommendation(db, staff_id, days)
