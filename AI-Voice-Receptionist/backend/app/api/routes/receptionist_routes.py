
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.auth.permissions import require_any_role, AuthorizationError
from app.database.connection import get_db
from app.services.public_info_service import PublicInfoService


router = APIRouter(
    prefix="/api/receptionist",
    tags=["Receptionist"],
)


def verify_receptionist_access(current_user: dict):
    try:
        require_any_role(current_user, ["receptionist", "admin"])
    except AuthorizationError as exc:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Receptionist or admin role required.",
        ) from exc


@router.get("/departments")
def get_departments(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_receptionist_access(current_user)
    return PublicInfoService.get_departments(db)


@router.get("/faculty")
def get_faculty(
    department_id: int | None = None,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_receptionist_access(current_user)
    return PublicInfoService.get_faculty(db, department_id)


@router.get("/programmes")
def get_programmes(
    department_id: int | None = None,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_receptionist_access(current_user)
    return PublicInfoService.get_programmes(db, department_id)


@router.get("/facilities")
def get_facilities(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_receptionist_access(current_user)
    return PublicInfoService.get_facilities(db)


@router.get("/admissions")
def get_admissions(
    academic_year: str | None = None,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_receptionist_access(current_user)
    return PublicInfoService.get_admissions(db, academic_year)


@router.get("/faqs")
def get_faqs(
    category: str | None = None,
    language: str = "en",
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_receptionist_access(current_user)
    return PublicInfoService.get_faqs(db, category, language)
