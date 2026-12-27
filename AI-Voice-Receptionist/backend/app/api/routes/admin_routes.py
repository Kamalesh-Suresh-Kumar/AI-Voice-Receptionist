
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.auth.permissions import AuthorizationError, require_role
from app.database.connection import get_db
from app.services.student_data_service import StudentDataService


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"],
)


def verify_admin(current_user: dict):
    try:
        require_role(current_user, "admin")
    except AuthorizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


def handle_admin_error(exc: Exception):
    if isinstance(exc, AuthorizationError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    if isinstance(exc, LookupError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    raise exc


@router.get("/students/{student_id}/attendance")
def get_student_attendance(
    student_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_admin(current_user)

    try:
        return StudentDataService.attendance_summary(
            db,
            current_user,
            target_student_id=student_id,
        )
    except (AuthorizationError, LookupError) as exc:
        handle_admin_error(exc)


@router.get("/students/{student_id}/fees")
def get_student_fees(
    student_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_admin(current_user)

    try:
        return StudentDataService.fee_summary(
            db,
            current_user,
            target_student_id=student_id,
        )
    except (AuthorizationError, LookupError) as exc:
        handle_admin_error(exc)


@router.get("/students/{student_id}/results")
def get_student_results(
    student_id: int,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_admin(current_user)

    try:
        return StudentDataService.exam_results(
            db,
            current_user,
            target_student_id=student_id,
        )
    except (AuthorizationError, LookupError) as exc:
        handle_admin_error(exc)
