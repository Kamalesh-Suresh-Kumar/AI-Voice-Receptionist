from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint, Date, ForeignKey, Identity, Numeric, SmallInteger,
    String, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'graduated', 'withdrawn', 'suspended')", name="ck_student_status"),
        {"schema": "student"},
    )

    student_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("public.users.user_id", ondelete="SET NULL"), unique=True)
    register_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    department_id: Mapped[int] = mapped_column(ForeignKey("public.departments.department_id"), nullable=False)
    programme_id: Mapped[int] = mapped_column(ForeignKey("public.programmes.programme_id"), nullable=False)
    admission_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")


class AcademicTerm(Base):
    __tablename__ = "academic_terms"
    __table_args__ = (
        UniqueConstraint("academic_year", "semester", name="uq_academic_year_semester"),
        CheckConstraint("semester > 0", name="ck_semester_positive"),
        CheckConstraint("end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="ck_term_dates"),
        {"schema": "student"},
    )

    term_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    semester: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = {"schema": "student"}

    course_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    course_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    course_name: Mapped[str] = mapped_column(String(200), nullable=False)
    credits: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))


class CourseEnrollment(Base):
    __tablename__ = "course_enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", "term_id", name="uq_student_course_term"),
        {"schema": "student"},
    )

    enrollment_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student.students.student_id", ondelete="CASCADE"), nullable=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("student.courses.course_id"), nullable=False)
    term_id: Mapped[int] = mapped_column(ForeignKey("student.academic_terms.term_id"), nullable=False)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        CheckConstraint("attendance_status IN ('present', 'absent', 'onduty', 'leave')", name="ck_attendance_status"),
        UniqueConstraint("enrollment_id", "class_date", name="uq_attendance_enrollment_date"),
        {"schema": "student"},
    )

    attendance_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("student.course_enrollments.enrollment_id", ondelete="CASCADE"), nullable=False)
    class_date: Mapped[date] = mapped_column(Date, nullable=False)
    attendance_status: Mapped[str] = mapped_column(String(20), nullable=False)


class FeeRecord(Base):
    __tablename__ = "fee_records"
    __table_args__ = (
        CheckConstraint("amount_due >= 0", name="ck_fee_due_nonnegative"),
        CheckConstraint("amount_paid >= 0 AND amount_paid <= amount_due", name="ck_fee_paid_range"),
        CheckConstraint("status IN ('pending', 'partial', 'paid', 'waived')", name="ck_fee_status"),
        {"schema": "student"},
    )

    fee_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student.students.student_id", ondelete="CASCADE"), nullable=False)
    term_id: Mapped[int | None] = mapped_column(ForeignKey("student.academic_terms.term_id"))
    fee_type: Mapped[str] = mapped_column(String(100), nullable=False)
    amount_due: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")


class ExamResult(Base):
    __tablename__ = "exam_results"
    __table_args__ = (
        CheckConstraint("marks_obtained IS NULL OR marks_obtained >= 0", name="ck_marks_nonnegative"),
        CheckConstraint("maximum_marks IS NULL OR maximum_marks > 0", name="ck_max_marks_positive"),
        CheckConstraint("marks_obtained IS NULL OR maximum_marks IS NULL OR marks_obtained <= maximum_marks", name="ck_marks_within_max"),
        UniqueConstraint("enrollment_id", "exam_type", name="uq_result_enrollment_exam"),
        {"schema": "student"},
    )

    result_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("student.course_enrollments.enrollment_id", ondelete="CASCADE"), nullable=False)
    exam_type: Mapped[str] = mapped_column(String(100), nullable=False)
    marks_obtained: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    maximum_marks: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    grade: Mapped[str | None] = mapped_column(String(10))
    result_status: Mapped[str | None] = mapped_column(String(30))
