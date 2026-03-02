from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import staff_mobile_service, skill_engine_service

router = APIRouter(prefix="/staff", tags=["Staff Mobile APIs"])


@router.get("/dashboard/{staff_id}")
def staff_dashboard(
    staff_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Staff dashboard - quick overview optimized for mobile home screen."""
    return staff_mobile_service.get_dashboard(db, staff_id, days)


@router.get("/training/{staff_id}")
def staff_training(
    staff_id: int,
    db: Session = Depends(get_db),
):
    """Staff training list - pending & completed trainings for mobile."""
    return staff_mobile_service.get_training_list(db, staff_id)


@router.get("/progress/{staff_id}")
def staff_progress(
    staff_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Staff progress - skill scores & growth tracking for mobile."""
    return staff_mobile_service.get_progress(db, staff_id, days)


@router.get("/skill-profile/{staff_id}")
def staff_skill_profile(
    staff_id: int,
    db: Session = Depends(get_db),
):
    """Staff skill profile - detailed skill matrix with strengths & weaknesses."""
    return skill_engine_service.get_skill_profile(db, staff_id)
