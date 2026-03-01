from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.models.knowledge import KnowledgeBase


def add_knowledge(db: Session, title: str, content: str, department: str | None = None, source_type: str = "manual") -> KnowledgeBase:
    """Add a new knowledge base entry."""
    entry = KnowledgeBase(
        title=title,
        content=content,
        department=department,
        source_type=source_type,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def search_knowledge(
    db: Session,
    query: str | None = None,
    department: str | None = None,
    source_type: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[KnowledgeBase]:
    """Search knowledge base with optional filters."""
    stmt = db.query(KnowledgeBase)

    if query:
        pattern = f"%{query}%"
        stmt = stmt.filter(
            or_(
                KnowledgeBase.title.ilike(pattern),
                KnowledgeBase.content.ilike(pattern),
            )
        )

    if department:
        stmt = stmt.filter(KnowledgeBase.department == department)

    if source_type:
        stmt = stmt.filter(KnowledgeBase.source_type == source_type)

    return stmt.order_by(KnowledgeBase.created_at.desc()).offset(skip).limit(limit).all()
