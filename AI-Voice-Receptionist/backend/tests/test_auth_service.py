
import os

import pytest

from app.auth.auth_service import authenticate_user
from app.database.connection import SessionLocal


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def test_student_login(db):
    password = os.environ["MOCK_STUDENT_PASSWORD"]

    result = authenticate_user(
        db, "demo.student01", password
    )

    assert result is not None
    assert result["username"] == "demo.student01"
    assert "student" in result["roles"]


def test_admin_login(db):
    password = os.environ["MOCK_ADMIN_PASSWORD"]

    result = authenticate_user(
        db, "demo.admin", password
    )

    assert result is not None
    assert result["username"] == "demo.admin"
    assert "admin" in result["roles"]


def test_invalid_password(db):
    result = authenticate_user(
        db, "demo.student01", "DefinitelyWrongPassword"
    )

    assert result is None
