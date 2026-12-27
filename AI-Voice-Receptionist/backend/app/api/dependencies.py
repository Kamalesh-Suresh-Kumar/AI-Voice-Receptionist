
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.token_service import decode_access_token
from app.database.connection import get_db
from app.database.models.public_models import User, Role, UserRole


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> dict:
    """Validate the access token and retrieve the current user."""

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized

    payload = decode_access_token(credentials.credentials)

    if payload is None:
        raise unauthorized

    user = db.scalar(
        select(User).where(User.username == payload.get("username"))
    )

    if user is None or not user.is_active:
        raise unauthorized

    if str(user.user_id) != payload.get("sub"):
        raise unauthorized

    roles = db.scalars(
        select(Role.role_name)
        .join(UserRole, Role.role_id == UserRole.role_id)
        .where(UserRole.user_id == user.user_id)
        .order_by(Role.role_name)
    ).all()

    return {
        "user_id": user.user_id,
        "username": user.username,
        "roles": list(roles),
    }
