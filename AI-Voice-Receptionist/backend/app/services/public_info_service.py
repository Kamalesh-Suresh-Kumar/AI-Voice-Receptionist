
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.public_models import (
    Department,
    Faculty,
    Programme,
    Facility,
    AdmissionCutoff,
    CollegeFAQ,
)


class PublicInfoService:

    @staticmethod
    def get_departments(db: Session):
        statement = (
            select(Department)
            .where(Department.is_active.is_(True))
            .order_by(Department.name)
        )
        records = db.scalars(statement).all()

        return [
            {
                "department_id": item.department_id,
                "name": item.name,
                "code": item.code,
                "description": item.description,
            }
            for item in records
        ]

    @staticmethod
    def get_faculty(db: Session, department_id: int | None = None):
        statement = select(Faculty).where(Faculty.is_active.is_(True))

        if department_id is not None:
            statement = statement.where(
                Faculty.department_id == department_id
            )

        statement = statement.order_by(Faculty.name)
        records = db.scalars(statement).all()

        return [
            {
                "faculty_id": item.faculty_id,
                "department_id": item.department_id,
                "name": item.name,
                "designation": item.designation,
                "email": item.email,
                "is_head": item.is_head,
            }
            for item in records
        ]

    @staticmethod
    def get_programmes(db: Session, department_id: int | None = None):
        statement = select(Programme).where(
            Programme.is_active.is_(True)
        )

        if department_id is not None:
            statement = statement.where(
                Programme.department_id == department_id
            )

        statement = statement.order_by(Programme.name)
        records = db.scalars(statement).all()

        return [
            {
                "programme_id": item.programme_id,
                "department_id": item.department_id,
                "name": item.name,
                "programme_code": item.programme_code,
                "level": item.level,
                "duration_years": (
                    float(item.duration_years)
                    if item.duration_years is not None
                    else None
                ),
            }
            for item in records
        ]

    @staticmethod
    def get_facilities(db: Session):
        statement = (
            select(Facility)
            .where(Facility.is_active.is_(True))
            .order_by(Facility.name)
        )
        records = db.scalars(statement).all()

        return [
            {
                "facility_id": item.facility_id,
                "name": item.name,
                "category": item.category,
                "description": item.description,
                "location": item.location,
            }
            for item in records
        ]

    @staticmethod
    def get_admissions(db: Session, academic_year: str | None = None):
        statement = (
            select(AdmissionCutoff, Programme)
            .join(
                Programme,
                AdmissionCutoff.programme_id == Programme.programme_id,
            )
            .where(Programme.is_active.is_(True))
        )

        if academic_year is not None:
            statement = statement.where(
                AdmissionCutoff.academic_year == academic_year
            )

        statement = statement.order_by(
            AdmissionCutoff.academic_year.desc(),
            Programme.name,
        )

        records = db.execute(statement).all()

        return [
            {
                "cutoff_id": cutoff.cutoff_id,
                "programme_id": programme.programme_id,
                "programme_name": programme.name,
                "academic_year": cutoff.academic_year,
                "opening_cutoff": (
                    float(cutoff.opening_cutoff)
                    if cutoff.opening_cutoff is not None
                    else None
                ),
                "closing_cutoff": (
                    float(cutoff.closing_cutoff)
                    if cutoff.closing_cutoff is not None
                    else None
                ),
            }
            for cutoff, programme in records
        ]

    @staticmethod
    def get_faqs(
        db: Session,
        category: str | None = None,
        language: str = "en",
    ):
        statement = select(CollegeFAQ).where(
            CollegeFAQ.is_published.is_(True),
            CollegeFAQ.language == language,
        )

        if category is not None:
            statement = statement.where(
                CollegeFAQ.category == category
            )

        statement = statement.order_by(CollegeFAQ.faq_id)
        records = db.scalars(statement).all()

        return [
            {
                "faq_id": item.faq_id,
                "question": item.question,
                "answer": item.answer,
                "category": item.category,
                "language": item.language,
            }
            for item in records
        ]
