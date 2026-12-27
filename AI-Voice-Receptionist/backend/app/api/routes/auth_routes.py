
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.auth_service import authenticate_user
from app.auth.token_service import create_access_token
from app.api.dependencies import get_current_user
from app.database.connection import get_db


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)


@router.post("/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate a user and issue an access token."""

    user = authenticate_user(
        db,
        request.username,
        request.password,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    access_token = create_access_token(user)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 1800,
        "user": {
            "user_id": user["user_id"],
            "username": user["username"],
            "roles": user["roles"],
        },
    }


@router.get("/me")
def get_me(
    current_user: dict = Depends(get_current_user),
):
    """Return the currently authenticated user's details."""

    return current_user
