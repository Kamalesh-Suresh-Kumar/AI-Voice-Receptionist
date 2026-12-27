
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..auth.permissions import AuthorizationError, has_role
from ..database.models import (
    AttendanceRecord,
    Course,
    CourseEnrollment,
    ExamResult,
    FeeRecord,
    Student,
)


class StudentDataService:
    """Read-only student queries with authenticated ownership checks."""

    @staticmethod
    def _resolve_student_id(
        db: Session,
        authenticated_user: dict,
        target_student_id: int | None = None,
    ) -> int:
        """Resolve the student record allowed for the authenticated user."""

        if not isinstance(authenticated_user, dict):
            raise AuthorizationError("Invalid authenticated user.")

        # Admins can access a specifically selected student.
        if has_role(authenticated_user, "admin"):
            if target_student_id is None:
                raise AuthorizationError("Target student ID is required.")

            student_id = db.scalar(
                select(Student.student_id).where(
                    Student.student_id == target_student_id
                )
            )

            if student_id is None:
                raise LookupError("Student record not found.")

            return student_id

        # Students can access only their own records.
        if has_role(authenticated_user, "student"):
            if target_student_id is not None:
                raise AuthorizationError(
                    "Students cannot select another student account."
                )

            user_id = authenticated_user.get("user_id")

            if not isinstance(user_id, int) or isinstance(user_id, bool):
                raise AuthorizationError("Invalid student account.")

            student_id = db.scalar(
                select(Student.student_id).where(
                    Student.user_id == user_id
                )
            )

            if student_id is None:
                raise LookupError(
                    "No student record is linked to this account."
                )

            return student_id

        raise AuthorizationError(
            "Access denied. Student data access is not permitted."
        )

    @staticmethod
    def attendance_summary(
        db: Session,
        authenticated_user: dict,
        target_student_id: int | None = None,
    ) -> dict:
        student_id = StudentDataService._resolve_student_id(
            db, authenticated_user, target_student_id
        )

        stmt = (
            select(
                func.count(AttendanceRecord.attendance_id).label("total"),
                func.sum(
                    case(
                        (
                            AttendanceRecord.attendance_status.in_(
                                ["present", "onduty"]
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ).label("attended"),
            )
            .join(
                CourseEnrollment,
                AttendanceRecord.enrollment_id
                == CourseEnrollment.enrollment_id,
            )
            .where(CourseEnrollment.student_id == student_id)
        )

        row = db.execute(stmt).one()
        total = int(row.total or 0)
        attended = int(row.attended or 0)

        return {
            "student_id": student_id,
            "classes_recorded": total,
            "classes_attended": attended,
            "attendance_percentage": (
                round(attended * 100 / total, 2) if total else None
            ),
        }

    @staticmethod
    def fee_summary(
        db: Session,
        authenticated_user: dict,
        target_student_id: int | None = None,
    ) -> dict:
        student_id = StudentDataService._resolve_student_id(
            db, authenticated_user, target_student_id
        )

        stmt = (
            select(
                func.coalesce(
                    func.sum(FeeRecord.amount_due), 0
                ).label("due"),
                func.coalesce(
                    func.sum(FeeRecord.amount_paid), 0
                ).label("paid"),
            )
            .where(FeeRecord.student_id == student_id)
        )

        row = db.execute(stmt).one()
        due = float(row.due)
        paid = float(row.paid)

        return {
            "student_id": student_id,
            "total_due": round(due, 2),
            "total_paid": round(paid, 2),
            "outstanding": round(due - paid, 2),
        }

    @staticmethod
    def exam_results(
        db: Session,
        authenticated_user: dict,
        target_student_id: int | None = None,
    ) -> list[dict]:
        """Return published examination results for an authorized student."""

        student_id = StudentDataService._resolve_student_id(
            db, authenticated_user, target_student_id
        )

        stmt = (
            select(
                Course.course_code,
                Course.course_name,
                ExamResult.exam_type,
                ExamResult.marks_obtained,
                ExamResult.maximum_marks,
                ExamResult.grade,
                ExamResult.result_status,
            )
            .join(
                CourseEnrollment,
                ExamResult.enrollment_id
                == CourseEnrollment.enrollment_id,
            )
            .join(
                Course,
                CourseEnrollment.course_id == Course.course_id,
            )
            .where(
                CourseEnrollment.student_id == student_id,
                ExamResult.result_status == "published",
            )
            .order_by(
                Course.course_code,
                ExamResult.exam_type,
            )
        )

        return [
            {
                "course_code": row.course_code,
                "course_name": row.course_name,
                "exam_type": row.exam_type,
                "marks_obtained": (
                    float(row.marks_obtained)
                    if row.marks_obtained is not None
                    else None
                ),
                "maximum_marks": (
                    float(row.maximum_marks)
                    if row.maximum_marks is not None
                    else None
                ),
                "grade": row.grade,
            }
            for row in db.execute(stmt).all()
        ]
