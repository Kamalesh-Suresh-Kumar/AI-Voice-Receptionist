from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.models import Department, Programme, Faculty, CollegeFAQ


class PublicDataService:
    """Read-only public college-information queries."""

    @staticmethod
    def list_departments(db: Session) -> list[dict]:
        rows = db.execute(
            select(Department.name, Department.code)
            .where(Department.is_active.is_(True))
            .order_by(Department.name)
        ).all()
        return [{"name": row.name, "code": row.code} for row in rows]

    @staticmethod
    def programmes_for_department(db: Session, department_name: str) -> list[dict]:
        stmt = (
            select(Programme.name, Programme.level, Department.name.label("department"))
            .join(Department, Programme.department_id == Department.department_id)
            .where(Department.name.ilike(department_name), Programme.is_active.is_(True))
            .order_by(Programme.level, Programme.name)
        )
        return [
            {"name": row.name, "level": row.level, "department": row.department}
            for row in db.execute(stmt).all()
        ]

    @staticmethod
    def published_faqs(db: Session, category: str | None = None) -> list[dict]:
        stmt = select(CollegeFAQ).where(CollegeFAQ.is_published.is_(True))
        if category:
            stmt = stmt.where(CollegeFAQ.category.ilike(category))
        return [
            {"question": row.question, "answer": row.answer, "language": row.language}
            for row in db.scalars(stmt.order_by(CollegeFAQ.faq_id)).all()
        ]
