
import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv

from app.database.connection import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / ".env", override=False)

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

if not JWT_SECRET_KEY or len(JWT_SECRET_KEY) < 32:
    raise RuntimeError(
        "JWT_SECRET_KEY is missing or too short. "
        "Set a strong secret in the project-root .env file."
    )

if JWT_ALGORITHM != "HS256":
    raise RuntimeError("Only HS256 is supported by this token service.")

if not 1 <= JWT_ACCESS_TOKEN_EXPIRE_MINUTES <= 1440:
    raise RuntimeError("JWT token expiry must be between 1 and 1440 minutes.")


def create_access_token(user: dict) -> str:
    """Create a signed JWT access token for an authenticated user."""

    user_id = user.get("user_id")
    username = user.get("username")

    if user_id is None or not isinstance(username, str) or not username:
        raise ValueError("Valid authenticated user details are required.")

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "username": username,
        "iat": now,
        "exp": now + timedelta(
            minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        ),
        "type": "access",
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict | None:
    """Validate a JWT and return its payload."""

    if not isinstance(token, str) or not token:
        return None

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={
                "require": ["sub", "exp", "iat", "type"],
            },
        )

        if payload.get("type") != "access":
            return None

        return payload

    except jwt.InvalidTokenError:
        return None
