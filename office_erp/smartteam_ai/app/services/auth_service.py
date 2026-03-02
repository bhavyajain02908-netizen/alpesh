"""
Authentication Service - JWT tokens, password hashing, login/refresh.

Production-ready auth with:
  - bcrypt password hashing (direct bcrypt library)
  - JWT access + refresh tokens via python-jose
  - Configurable expiry via .env
"""

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

import bcrypt
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.staff import Staff
from app.models.role import Role
from app.models.role_permission import RolePermission
from app.models.permission import Permission

logger = logging.getLogger(__name__)


# --- Password Utilities ---

def hash_password(plain_password: str) -> str:
    """Hash a plain text password using bcrypt."""
    pwd_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain text password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


# --- JWT Token Utilities ---

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    settings = get_settings()
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT refresh token with longer expiry."""
    settings = get_settings()
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict | None:
    """Decode and validate a JWT token. Returns payload or None."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except JWTError as e:
        logger.warning(f"JWT decode error: {e}")
        return None


# --- Auth Operations ---

def authenticate_staff(db: Session, email: str, password: str) -> Staff | None:
    """Authenticate staff by email and password."""
    staff = db.query(Staff).filter(Staff.email == email).first()
    if not staff:
        logger.info(f"Login attempt for non-existent email: {email}")
        return None
    if not staff.is_active:
        logger.info(f"Login attempt for inactive staff: {email}")
        return None
    if not verify_password(password, staff.hashed_password):
        logger.info(f"Invalid password for: {email}")
        return None
    return staff


def login(db: Session, email: str, password: str) -> dict | None:
    """Login and return access + refresh tokens."""
    staff = authenticate_staff(db, email, password)
    if not staff:
        return None

    token_data = {"sub": str(staff.id), "email": staff.email}

    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    logger.info(f"Staff logged in: {email}")

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


def refresh_access_token(refresh_token: str) -> dict | None:
    """Validate refresh token and issue new access token."""
    payload = decode_token(refresh_token)
    if not payload:
        return None
    if payload.get("type") != "refresh":
        logger.warning("Token is not a refresh token")
        return None

    token_data = {"sub": payload["sub"], "email": payload["email"]}
    new_access_token = create_access_token(token_data)

    return {
        "access_token": new_access_token,
        "token_type": "bearer",
    }


def get_staff_by_id(db: Session, staff_id: str) -> Staff | None:
    """Get staff by UUID string."""
    try:
        uid = UUID(staff_id)
    except ValueError:
        return None
    return db.query(Staff).filter(Staff.id == uid).first()


def get_staff_permissions(db: Session, staff: Staff) -> list[str]:
    """Get all permission names for a staff member based on their role."""
    if not staff.role_id:
        return []

    perms = (
        db.query(Permission.name)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .filter(RolePermission.role_id == staff.role_id)
        .all()
    )
    return [p.name for p in perms]


def create_staff(
    db: Session,
    name: str,
    email: str,
    password: str,
    role_id: int | None = None,
    department: str | None = None,
    phone: str | None = None,
) -> Staff:
    """Create a new staff member with hashed password."""
    staff = Staff(
        name=name,
        email=email,
        hashed_password=hash_password(password),
        role_id=role_id,
        department=department,
        phone=phone,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)
    logger.info(f"Staff created: {email}")
    return staff
