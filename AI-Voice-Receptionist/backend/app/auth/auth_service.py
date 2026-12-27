
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.public_models import User, Role, UserRole
from app.auth.password import verify_password


def authenticate_user(
    db: Session,
    username: str,
    password: str,
) -> dict | None:
    """Authenticate a user and return their details and roles."""

    if not isinstance(username, str) or not username.strip():
        return None

    if not isinstance(password, str) or not password:
        return None

    user = db.scalar(
        select(User).where(User.username == username.strip())
    )

    if user is None or not user.is_active:
        return None

    if not verify_password(password, user.password_hash):
        return None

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
