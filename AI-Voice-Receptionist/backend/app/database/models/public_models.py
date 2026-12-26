from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Identity, Numeric,
    SmallInteger, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base


class InformationSource(Base):
    __tablename__ = "information_sources"
    __table_args__ = {"schema": "public"}

    source_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_by: Mapped[str | None] = mapped_column(String(150))
    notes: Mapped[str | None] = mapped_column(Text)


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = {"schema": "public"}

    department_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    code: Mapped[str | None] = mapped_column(String(30), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("public.information_sources.source_id"))


class Programme(Base):
    __tablename__ = "programmes"
    __table_args__ = (
        CheckConstraint("level IN ('UG', 'PG', 'PhD')", name="ck_programmes_level"),
        UniqueConstraint("department_id", "name", name="uq_programme_department_name"),
        {"schema": "public"},
    )

    programme_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("public.departments.department_id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    programme_code: Mapped[str | None] = mapped_column(String(50), unique=True)
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    duration_years: Mapped[Decimal | None] = mapped_column(Numeric(3, 1))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("public.information_sources.source_id"))


class Faculty(Base):
    __tablename__ = "faculty"
    __table_args__ = {"schema": "public"}

    faculty_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    department_id: Mapped[int] = mapped_column(ForeignKey("public.departments.department_id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    designation: Mapped[str | None] = mapped_column(String(150))
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    is_head: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("public.information_sources.source_id"))


class Facility(Base):
    __tablename__ = "facilities"
    __table_args__ = {"schema": "public"}

    facility_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("public.information_sources.source_id"))


class AdmissionCutoff(Base):
    __tablename__ = "admission_cutoffs"
    __table_args__ = (
        CheckConstraint("opening_cutoff IS NULL OR closing_cutoff IS NULL OR opening_cutoff >= closing_cutoff", name="ck_cutoff_order"),
        UniqueConstraint("programme_id", "academic_year", name="uq_cutoff_programme_year"),
        {"schema": "public"},
    )

    cutoff_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    programme_id: Mapped[int] = mapped_column(ForeignKey("public.programmes.programme_id"), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    opening_cutoff: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    closing_cutoff: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("public.information_sources.source_id"))


class CollegeFAQ(Base):
    __tablename__ = "college_faqs"
    __table_args__ = {"schema": "public"}

    faq_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(20), nullable=False, default="en")
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("public.information_sources.source_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "public"}

    user_id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    username: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = {"schema": "public"}

    role_id: Mapped[int] = mapped_column(SmallInteger, Identity(), primary_key=True)
    role_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = {"schema": "public"}

    user_id: Mapped[int] = mapped_column(ForeignKey("public.users.user_id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("public.roles.role_id", ondelete="CASCADE"), primary_key=True)
