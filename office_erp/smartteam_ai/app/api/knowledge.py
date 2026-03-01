from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime

from app.database import get_db
from app.services import knowledge_service

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


# --- Pydantic Schemas ---

class KnowledgeCreate(BaseModel):
    title: str
    content: str
    department: str | None = None
    source_type: str = "manual"


class KnowledgeResponse(BaseModel):
    id: int
    title: str
    content: str
    department: str | None
    source_type: str
    created_at: datetime

    class Config:
        from_attributes = True


# --- Routes ---

@router.post("/", response_model=KnowledgeResponse, status_code=201)
def create_knowledge(payload: KnowledgeCreate, db: Session = Depends(get_db)):
    """Add a new knowledge base entry."""
    entry = knowledge_service.add_knowledge(
        db=db,
        title=payload.title,
        content=payload.content,
        department=payload.department,
        source_type=payload.source_type,
    )
    return entry


@router.get("/", response_model=list[KnowledgeResponse])
def list_knowledge(
    q: str | None = Query(None, description="Search in title and content"),
    department: str | None = Query(None, description="Filter by department"),
    source_type: str | None = Query(None, description="Filter by source type"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Search and list knowledge base entries."""
    return knowledge_service.search_knowledge(
        db=db,
        query=q,
        department=department,
        source_type=source_type,
        skip=skip,
        limit=limit,
    )
