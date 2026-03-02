from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr

from app.database import get_db
from app.models.staff import Staff
from app.services import auth_service
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


# --- Schemas ---

class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class StaffMeResponse(BaseModel):
    id: str
    name: str
    email: str
    phone: str | None = None
    department: str | None = None
    role: str | None = None
    permissions: list[str] = []
    is_active: bool

    class Config:
        from_attributes = True


# --- Routes ---

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate staff and return JWT access + refresh tokens."""
    result = auth_service.login(db, payload.email, payload.password)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return result


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest):
    """Exchange a valid refresh token for a new access token."""
    result = auth_service.refresh_access_token(payload.refresh_token)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    return result


@router.get("/me", response_model=StaffMeResponse)
def get_me(
    current_user: Staff = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get current authenticated staff profile with role & permissions."""
    permissions = auth_service.get_staff_permissions(db, current_user)

    return {
        "id": str(current_user.id),
        "name": current_user.name,
        "email": current_user.email,
        "phone": current_user.phone,
        "department": current_user.department,
        "role": current_user.role.name if current_user.role else None,
        "permissions": permissions,
        "is_active": current_user.is_active,
    }
