from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..database.models import (
    AttendanceRecord, CourseEnrollment, FeeRecord, Student,
)


class StudentDataService:
    """Read-only student queries. Always scope by the authenticated student_id."""

    @staticmethod
    def attendance_summary(db: Session, authenticated_student_id: int) -> dict:
        stmt = (
            select(
                func.count(AttendanceRecord.attendance_id).label("total"),
                func.sum(
                    case(
                        (AttendanceRecord.attendance_status.in_(["present", "onduty"]), 1),
                        else_=0,
                    )
                ).label("attended"),
            )
            .join(CourseEnrollment, AttendanceRecord.enrollment_id == CourseEnrollment.enrollment_id)
            .where(CourseEnrollment.student_id == authenticated_student_id)
        )
        row = db.execute(stmt).one()
        total = int(row.total or 0)
        attended = int(row.attended or 0)
        return {
            "student_id": authenticated_student_id,
            "classes_recorded": total,
            "classes_attended": attended,
            "attendance_percentage": round(attended * 100 / total, 2) if total else None,
        }

    @staticmethod
    def fee_summary(db: Session, authenticated_student_id: int) -> dict:
        stmt = select(
            func.coalesce(func.sum(FeeRecord.amount_due), 0).label("due"),
            func.coalesce(func.sum(FeeRecord.amount_paid), 0).label("paid"),
        ).where(FeeRecord.student_id == authenticated_student_id)
        row = db.execute(stmt).one()
        due = float(row.due)
        paid = float(row.paid)
        return {
            "student_id": authenticated_student_id,
            "total_due": round(due, 2),
            "total_paid": round(paid, 2),
            "outstanding": round(due - paid, 2),
        }


    @staticmethod
    def exam_results(db: Session, authenticated_student_id: int) -> list[dict]:
        """Return published results belonging only to the authenticated student."""
        from ..database.models import ExamResult, Course, CourseEnrollment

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
            .join(CourseEnrollment, ExamResult.enrollment_id == CourseEnrollment.enrollment_id)
            .join(Course, CourseEnrollment.course_id == Course.course_id)
            .where(
                CourseEnrollment.student_id == authenticated_student_id,
                ExamResult.result_status == "published",
            )
            .order_by(Course.course_code, ExamResult.exam_type)
        )
        return [
            {
                "course_code": row.course_code,
                "course_name": row.course_name,
                "exam_type": row.exam_type,
                "marks_obtained": float(row.marks_obtained) if row.marks_obtained is not None else None,
                "maximum_marks": float(row.maximum_marks) if row.maximum_marks is not None else None,
                "grade": row.grade,
            }
            for row in db.execute(stmt).all()
        ]
