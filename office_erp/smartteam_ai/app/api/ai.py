from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.core.config import get_settings
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["AI Integration"])


# --- Schemas ---

class TrainingContentRequest(BaseModel):
    topic: str
    department: str | None = None
    difficulty: str = "beginner"


class AIStatusResponse(BaseModel):
    ai_enabled: bool
    provider: str
    model: str
    base_url: str


# --- Routes ---

@router.get("/status", response_model=AIStatusResponse)
def ai_status():
    """Check AI provider, model, and whether it's enabled."""
    return ai_service.get_ai_info()


@router.post("/generate-content")
async def generate_content(payload: TrainingContentRequest):
    """Generate training content using AI (falls back to templates if AI not configured)."""
    result = await ai_service.generate_training_content(
        topic=payload.topic,
        department=payload.department,
        difficulty=payload.difficulty,
    )
    return result


@router.get("/performance/{staff_id}")
async def staff_performance(
    staff_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Analyze staff performance with AI insights (falls back to rule-based)."""
    result = await ai_service.analyze_staff_performance(db, staff_id, days)
    return result


@router.get("/recommend/{staff_id}")
async def recommend(
    staff_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Get AI-powered training recommendations (falls back to rule-based)."""
    result = await ai_service.recommend_training(db, staff_id, days)
    return result
