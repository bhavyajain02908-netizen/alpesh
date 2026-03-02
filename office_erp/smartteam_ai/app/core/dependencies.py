"""
Auth Dependencies - FastAPI dependency injection for authentication & RBAC.

Usage in routes:
    @router.get("/protected")
    def protected_route(current_user: Staff = Depends(get_current_user)):
        ...

    @router.get("/admin-only")
    def admin_route(current_user: Staff = Depends(require_permission("manage_staff"))):
        ...
"""

import logging
from functools import wraps

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.staff import Staff
from app.services.auth_service import decode_token, get_staff_by_id, get_staff_permissions

logger = logging.getLogger(__name__)

# OAuth2 scheme - expects "Authorization: Bearer <token>" header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Staff:
    """Dependency: Extract and validate current user from JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_token(token)
    if payload is None:
        raise credentials_exception

    if payload.get("type") != "access":
        raise credentials_exception

    staff_id = payload.get("sub")
    if staff_id is None:
        raise credentials_exception

    staff = get_staff_by_id(db, staff_id)
    if staff is None:
        raise credentials_exception

    if not staff.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    return staff


def require_permission(permission_name: str):
    """Dependency factory: Require a specific permission for access.

    Returns a FastAPI dependency that checks if the current user
    has the specified permission through their role.

    Usage:
        @router.get("/admin")
        def admin_route(user: Staff = Depends(require_permission("manage_staff"))):
            ...
    """
    def permission_dependency(
        current_user: Staff = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> Staff:
        permissions = get_staff_permissions(db, current_user)

        if permission_name not in permissions:
            logger.warning(
                f"Permission denied: {current_user.email} lacks '{permission_name}'"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission required: {permission_name}",
            )

        return current_user

    return permission_dependency
