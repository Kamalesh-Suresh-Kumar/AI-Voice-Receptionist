
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.auth.permissions import AuthorizationError
from app.database.connection import get_db
from app.services.student_data_service import StudentDataService


router = APIRouter(
    prefix="/api/student",
    tags=["Student"],
)


def handle_student_data_error(exc: Exception):
    if isinstance(exc, AuthorizationError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )

    if isinstance(exc, LookupError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

    raise exc


@router.get("/attendance")
def get_attendance(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return StudentDataService.attendance_summary(
            db,
            current_user,
        )
    except (AuthorizationError, LookupError) as exc:
        handle_student_data_error(exc)


@router.get("/fees")
def get_fees(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return StudentDataService.fee_summary(
            db,
            current_user,
        )
    except (AuthorizationError, LookupError) as exc:
        handle_student_data_error(exc)


@router.get("/results")
def get_results(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return StudentDataService.exam_results(
            db,
            current_user,
        )
    except (AuthorizationError, LookupError) as exc:
        handle_student_data_error(exc)
