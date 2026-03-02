from sqlalchemy import Column, Integer, String, Text, DateTime, func
from app.database import Base


class InternalActivityLog(Base):
    __tablename__ = "internal_activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    staff_id = Column(Integer, nullable=False, index=True)
    activity_type = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<ActivityLog id={self.id} staff={self.staff_id} type='{self.activity_type}'>"
