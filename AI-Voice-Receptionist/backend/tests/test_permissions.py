
import pytest

from app.auth.permissions import (
    AuthorizationError,
    has_role,
    has_any_role,
    require_role,
    require_any_role,
)


student = {
    "user_id": 1,
    "username": "demo.student01",
    "roles": ["student"],
}

admin = {
    "user_id": 2,
    "username": "demo.admin",
    "roles": ["admin"],
}

receptionist = {
    "user_id": 3,
    "username": "demo.receptionist",
    "roles": ["receptionist"],
}


def test_student_has_student_role():
    assert has_role(student, "student")


def test_student_cannot_access_admin_role():
    assert not has_role(student, "admin")


def test_admin_has_admin_role():
    assert has_role(admin, "admin")


def test_receptionist_has_receptionist_role():
    assert has_role(receptionist, "receptionist")


def test_user_has_any_allowed_role():
    assert has_any_role(student, ["student", "admin"])


def test_user_without_required_role_is_rejected():
    with pytest.raises(AuthorizationError):
        require_role(student, "admin")


def test_user_with_required_role_is_allowed():
    require_role(admin, "admin")


def test_invalid_role_is_rejected():
    assert not has_role(admin, "superuser")


def test_require_any_role_rejects_access():
    with pytest.raises(AuthorizationError):
        require_any_role(student, ["admin", "receptionist"])
