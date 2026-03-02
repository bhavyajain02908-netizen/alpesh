from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.models.staff import Staff
from app.core.dependencies import require_permission
from app.services import dashboard_service, skill_engine_service

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])


# --- Response Schemas ---

class OverviewResponse(BaseModel):
    total_staff: int
    active_trainings: int
    completed_trainings: int
    pending_trainings: int
    department_wise_training_count: dict
    skill_gap_alert_count: int


class StaffPerformanceItem(BaseModel):
    staff_id: str
    name: str
    email: str
    department: str | None = None
    role: str | None = None
    training_completion_rate: float
    performance_score: int


class StaffPerformanceResponse(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int
    results: list[StaffPerformanceItem]


class MostAssignedTraining(BaseModel):
    training_id: int | None = None
    assignment_count: int = 0


class DepartmentPerformance(BaseModel):
    tracked_staff_count: int = 0
    total_activities: int = 0
    avg_activities_per_staff: float = 0.0


class TrainingAnalyticsResponse(BaseModel):
    most_assigned_training: MostAssignedTraining
    completion_rate: float
    total_assignments: int
    total_completed: int
    average_completion_time_hours: float
    department_wise_performance: DepartmentPerformance
    status_distribution: dict


class DeptLearningItem(BaseModel):
    department: str
    staff_count: int
    learning_index: float
    avg_skill_score: float
    training_completion_rate: float
    engagement_rate: float
    gap_severity_index: float
    total_skill_gaps: int
    critical_skill_gaps: int


class DeptLearningIndexResponse(BaseModel):
    overall_learning_index: float
    department_count: int
    departments: dict


# --- Routes (Admin-only via require_permission) ---

@router.get("/overview", response_model=OverviewResponse)
def admin_overview(
    current_user: Staff = Depends(require_permission("view_reports")),
    db: Session = Depends(get_db),
):
    """System-wide overview: staff count, training stats, skill gap alerts.
    Requires: view_reports permission (admin, manager).
    """
    return dashboard_service.get_overview(db)


@router.get("/staff-performance", response_model=StaffPerformanceResponse)
def admin_staff_performance(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    department: str | None = Query(None, description="Filter by department"),
    current_user: Staff = Depends(require_permission("manage_staff")),
    db: Session = Depends(get_db),
):
    """Staff performance with training completion rates and scores.
    Paginated. Requires: manage_staff permission (admin only).
    """
    return dashboard_service.get_staff_performance(db, page, page_size, department)


@router.get("/training-analytics", response_model=TrainingAnalyticsResponse)
def admin_training_analytics(
    current_user: Staff = Depends(require_permission("view_reports")),
    db: Session = Depends(get_db),
):
    """Training analytics: completion rates, popular trainings, performance.
    Requires: view_reports permission (admin, manager).
    """
    return dashboard_service.get_training_analytics(db)


@router.get("/department-learning-index", response_model=DeptLearningIndexResponse)
def admin_department_learning_index(
    department: str | None = Query(None, description="Filter by department name"),
    current_user: Staff = Depends(require_permission("view_reports")),
    db: Session = Depends(get_db),
):
    """Department-wide learning index with skill, training, engagement metrics.
    Requires: view_reports permission (admin, manager).
    """
    return skill_engine_service.generate_department_learning_index(db, department)
