"""Offline metadata checks; does not require a running PostgreSQL server."""
from backend.app.database.base import Base
from backend.app.database import models  # noqa: F401


def test_expected_phase2_tables_are_registered():
    expected = {
        "public.departments",
        "public.programmes",
        "public.faculty",
        "public.facilities",
        "public.admission_cutoffs",
        "public.college_faqs",
        "public.information_sources",
        "public.users",
        "public.roles",
        "public.user_roles",
        "student.students",
        "student.academic_terms",
        "student.courses",
        "student.course_enrollments",
        "student.attendance_records",
        "student.fee_records",
        "student.exam_results",
    }
    assert expected.issubset(set(Base.metadata.tables))
