from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from app.database import get_db
from app.services import training_service

router = APIRouter(prefix="/training", tags=["Training Delivery"])


# --- Schemas ---

class AssignTrainingRequest(BaseModel):
    staff_id: int
    training_id: int


class TrainingAssignmentResponse(BaseModel):
    id: int
    staff_id: int
    training_id: int
    status: str
    assigned_at: datetime
    completed_at: datetime | None = None

    class Config:
        from_attributes = True


# --- Routes ---

@router.post("/assign", response_model=TrainingAssignmentResponse)
def assign_training(payload: AssignTrainingRequest, db: Session = Depends(get_db)):
    """Assign a training module to a staff member."""
    assignment = training_service.assign_training(
        db=db,
        staff_id=payload.staff_id,
        training_id=payload.training_id,
    )
    return assignment


@router.get("/{staff_id}", response_model=list[TrainingAssignmentResponse])
def get_assigned_training(
    staff_id: int,
    status: str | None = Query(None, description="Filter by status: assigned, completed"),
    db: Session = Depends(get_db),
):
    """Get all training assignments for a staff member."""
    return training_service.get_assigned_training(db, staff_id, status)


@router.post("/{assignment_id}/complete", response_model=TrainingAssignmentResponse)
def complete_training(assignment_id: int, db: Session = Depends(get_db)):
    """Mark a training assignment as completed."""
    assignment = training_service.complete_training(db, assignment_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    return assignment
