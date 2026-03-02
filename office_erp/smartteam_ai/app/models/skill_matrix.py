from sqlalchemy import Column, Integer, String, Float, DateTime, func
from app.database import Base


class StaffSkillMatrix(Base):
    __tablename__ = "staff_skill_matrix"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, nullable=False, index=True)
    skill_name = Column(String(100), nullable=False, index=True)
    skill_level = Column(Float, nullable=False, default=0.0)  # 0-100
    last_updated = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
