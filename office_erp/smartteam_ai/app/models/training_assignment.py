from sqlalchemy import Column, Integer, String, DateTime, func
from app.database import Base


class TrainingAssignment(Base):
    __tablename__ = "training_assignments"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, nullable=False, index=True)
    training_id = Column(Integer, nullable=False, index=True)
    status = Column(String(50), nullable=False, default="assigned", index=True)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
