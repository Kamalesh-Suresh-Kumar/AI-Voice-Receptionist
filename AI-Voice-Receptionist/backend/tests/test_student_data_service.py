
import pytest

from app.auth.permissions import AuthorizationError
from app.database.connection import SessionLocal
from app.database.models import Student
from app.services.student_data_service import StudentDataService


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def linked_student(db):
    student = db.scalar(
        __import__("sqlalchemy").select(Student).where(
            Student.user_id.is_not(None)
        )
    )

    if student is None:
        pytest.skip("No linked mock student account found.")

    return {
        "user_id": student.user_id,
        "username": "demo.student",
        "roles": ["student"],
    }


def test_student_can_view_own_attendance(db, linked_student):
    result = StudentDataService.attendance_summary(db, linked_student)

    assert result["student_id"] > 0
    assert result["classes_recorded"] >= 0


def test_student_can_view_own_fees(db, linked_student):
    result = StudentDataService.fee_summary(db, linked_student)

    assert result["student_id"] > 0
    assert result["total_due"] >= 0
    assert result["total_paid"] >= 0


def test_student_can_view_own_exam_results(db, linked_student):
    result = StudentDataService.exam_results(db, linked_student)

    assert isinstance(result, list)


def test_student_cannot_select_another_student(db, linked_student):
    with pytest.raises(AuthorizationError):
        StudentDataService.fee_summary(
            db,
            linked_student,
            target_student_id=999999,
        )


def test_receptionist_cannot_access_student_data(db):
    receptionist = {
        "user_id": 10,
        "username": "demo.receptionist",
        "roles": ["receptionist"],
    }

    with pytest.raises(AuthorizationError):
        StudentDataService.fee_summary(db, receptionist)


def test_admin_can_access_selected_student(db):
    admin = {
        "user_id": 2,
        "username": "demo.admin",
        "roles": ["admin"],
    }

    student_id = db.scalar(
        __import__("sqlalchemy").select(Student.student_id).limit(1)
    )

    if student_id is None:
        pytest.skip("No mock student records found.")

    result = StudentDataService.fee_summary(
        db,
        admin,
        target_student_id=student_id,
    )

    assert result["student_id"] == student_id


def test_admin_must_specify_student(db):
    admin = {
        "user_id": 2,
        "username": "demo.admin",
        "roles": ["admin"],
    }

    with pytest.raises(AuthorizationError):
        StudentDataService.fee_summary(db, admin)
