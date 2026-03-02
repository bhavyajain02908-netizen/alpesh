"""
Training Delivery Service - Assign, track, and complete training for staff.
"""

from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.training_assignment import TrainingAssignment


def assign_training(db: Session, staff_id: int, training_id: int) -> TrainingAssignment:
    """Assign a training module to a staff member."""
    assignment = TrainingAssignment(
        staff_id=staff_id,
        training_id=training_id,
        status="assigned",
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


def get_assigned_training(
    db: Session,
    staff_id: int,
    status: str | None = None,
) -> list[TrainingAssignment]:
    """Get all training assignments for a staff member, optionally filtered by status."""
    query = db.query(TrainingAssignment).filter(
        TrainingAssignment.staff_id == staff_id
    )
    if status:
        query = query.filter(TrainingAssignment.status == status)
    return query.order_by(TrainingAssignment.assigned_at.desc()).all()


def complete_training(db: Session, assignment_id: int) -> TrainingAssignment | None:
    """Mark a training assignment as completed."""
    assignment = db.query(TrainingAssignment).filter(
        TrainingAssignment.id == assignment_id
    ).first()

    if not assignment:
        return None

    assignment.status = "completed"
    assignment.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(assignment)
    return assignment


def get_assignment_by_id(db: Session, assignment_id: int) -> TrainingAssignment | None:
    """Get a single training assignment by ID."""
    return db.query(TrainingAssignment).filter(
        TrainingAssignment.id == assignment_id
    ).first()
