"""Seed clearly synthetic Phase II demo data; safe to rerun.

Run from the repository root after applying Alembic migrations:
    python -m scripts.seed_mock_data
"""
import hashlib
import os
from datetime import date, timedelta
from decimal import Decimal

from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database.connection import SessionLocal
from backend.app.database.models import (
    AcademicTerm, AdmissionCutoff, AttendanceRecord, CollegeFAQ,
    Course, CourseEnrollment, Department, ExamResult, Faculty, Facility,
    FeeRecord, InformationSource, Programme, Role, Student, User, UserRole,
)

load_dotenv()

DEPARTMENTS = [
    "Aeronautical Engineering", "Automobile Engineering",
    "Biomedical Engineering", "Biotechnology", "Chemical Engineering",
    "Civil Engineering", "Computer Science and Engineering",
    "Computer Science and Engineering (Cyber Security)",
    "Computer Science and Business Systems", "Computer Science and Design",
    "Electrical and Electronics Engineering",
    "Electronics and Communication Engineering", "Food Technology",
    "Artificial Intelligence and Data Science",
    "Artificial Intelligence and Machine Learning", "Mechanical Engineering",
    "Mechatronics Engineering", "Robotics and Automation",
    "Information Technology", "Humanities and Sciences",
]


def hash_password(password: str) -> str:
    """PBKDF2 hash for demo credentials; replace with the production auth policy."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"


def get_or_create(db: Session, model, filters: dict, values: dict | None = None):
    obj = db.scalar(select(model).filter_by(**filters))
    if obj is None:
        obj = model(**filters, **(values or {}))
        db.add(obj)
        db.flush()
    return obj


def seed(db: Session) -> None:
    source = get_or_create(
        db, InformationSource,
        {"source_name": "REC uploaded knowledge-base files (development seed)"},
        {"source_type": "manual",
         "source_url": "https://www.rajalakshmi.org/",
         "verified_by": "Project development seed",
         "notes": "Seed values extracted from uploaded project files. Re-verify before production."},
    )

    departments = {
        name: get_or_create(
            db, Department, {"name": name},
            {"source_id": source.source_id, "is_active": True},
        )
        for name in DEPARTMENTS
    }

    programme_specs = [
        ("Computer Science and Engineering", "B.E. Computer Science and Engineering", "UG", None),
        ("Computer Science and Engineering", "M.E. Computer Science and Engineering", "PG", None),
        ("Computer Science and Engineering", "Ph.D. in Computer Science and Engineering", "PhD", None),
        ("Electronics and Communication Engineering", "B.E. Electronics and Communication Engineering", "UG", None),
        ("Electronics and Communication Engineering", "M.E. Communication Systems", "PG", None),
        ("Electronics and Communication Engineering", "Ph.D. in Electronics and Communication Engineering", "PhD", None),
        ("Artificial Intelligence and Machine Learning", "B.Tech. Artificial Intelligence and Machine Learning", "UG", None),
        ("Artificial Intelligence and Data Science", "B.Tech. Artificial Intelligence and Data Science", "UG", None),
        ("Information Technology", "B.Tech. Information Technology", "UG", None),
        ("Robotics and Automation", "B.E. Robotics and Automation", "UG", None),
        ("Food Technology", "B.Tech. Food Technology", "UG", None),
        ("Management Studies", "MBA", "PG", Decimal("2.0")),
    ]
    programmes = {}
    for dept_name, programme_name, level, duration in programme_specs:
        dept = departments.get(dept_name)
        if dept is None:
            dept = get_or_create(db, Department, {"name": dept_name}, {"source_id": source.source_id})
            departments[dept_name] = dept
        programmes[programme_name] = get_or_create(
            db, Programme,
            {"department_id": dept.department_id, "name": programme_name},
            {"level": level, "duration_years": duration, "source_id": source.source_id},
        )

    hods = {
        "Computer Science and Engineering": "Dr. P. Kumar",
        "Electronics and Communication Engineering": "Dr. M. Palanivelan",
        "Information Technology": "Dr. Priya Vijay",
        "Artificial Intelligence and Machine Learning": "Dr. S. Baghavathi Priya",
        "Computer Science and Design": "Dr. P. Revathy",
        "Mechanical Engineering": "Dr. S.P. Srinivasan",
        "Robotics and Automation": "Dr. R. Giri",
        "Management Studies": "Dr. M. Uma Raman",
        "Humanities and Sciences": "Dr. M. Muthusamy",
    }
    for dept_name, person in hods.items():
        dept = departments.get(dept_name)
        if dept:
            get_or_create(
                db, Faculty,
                {"department_id": dept.department_id, "name": person, "is_head": True},
                {"designation": "Professor and Head", "source_id": source.source_id},
            )

    get_or_create(
        db, Facility, {"name": "Central Library"},
        {"category": "Library",
         "description": "The uploaded project knowledge base states that the Central Library holds more than 61,000 books and provides remote access to e-resources.",
         "source_id": source.source_id},
    )
    get_or_create(
        db, Facility, {"name": "Digital Library"},
        {"category": "Library", "description": "Digital Library facilities are available at Rajalakshmi Engineering College.",
         "source_id": source.source_id},
    )

    faqs = [
        ("How many undergraduate programmes does the college list?",
         "The uploaded project knowledge base states that Rajalakshmi Engineering College lists 19 undergraduate programmes.",
         "admissions"),
        ("What minor programme in Data Science is listed?",
         "Data Science is listed as a Minor Degree Programme for all departments.",
         "academics"),
        ("Which companies are listed among placement recruiters?",
         "Examples listed in the uploaded project knowledge base are Accenture, Amazon, Cognizant and Bosch.",
         "placements"),
    ]
    for question, answer, category in faqs:
        get_or_create(
            db, CollegeFAQ, {"question": question, "language": "en"},
            {"answer": answer, "category": category, "is_published": True, "source_id": source.source_id},
        )

    roles = {
        name: get_or_create(db, Role, {"role_name": name})
        for name in ("student", "receptionist", "admin")
    }

    # Create demo administrator account
    admin_username = "demo.admin"
    admin_password = os.getenv(
        "MOCK_ADMIN_PASSWORD",
        "AdminDemo@123"
    )

    admin_user = db.scalar(
        select(User).where(User.username == admin_username)
    )

    if admin_user is None:
        admin_user = User(
            username=admin_username,
            password_hash=hash_password(admin_password)
        )
        db.add(admin_user)
        db.flush()

    admin_role = db.get(
        UserRole,
        (admin_user.user_id, roles["admin"].role_id)
    )

    if admin_role is None:
        db.add(
            UserRole(
                user_id=admin_user.user_id,
                role_id=roles["admin"].role_id
            )
        )

    # Create demo receptionist account
    receptionist_username = "demo.receptionist"
    receptionist_password = os.getenv("MOCK_RECEPTIONIST_PASSWORD")

    if not receptionist_password:
        raise RuntimeError(
            "MOCK_RECEPTIONIST_PASSWORD is missing from the .env file."
        )

    receptionist_user = db.scalar(
        select(User).where(User.username == receptionist_username)
    )

    if receptionist_user is None:
        receptionist_user = User(
            username=receptionist_username,
            password_hash=hash_password(receptionist_password),
        )
        db.add(receptionist_user)
        db.flush()

    receptionist_role = db.get(
        UserRole,
        (receptionist_user.user_id, roles["receptionist"].role_id),
    )

    if receptionist_role is None:
        db.add(
            UserRole(
                user_id=receptionist_user.user_id,
                role_id=roles["receptionist"].role_id,
            )
        )

    term1 = get_or_create(
        db, AcademicTerm, {"academic_year": "2026-2027", "semester": 1},
        {"start_date": date(2026, 7, 1), "end_date": date(2026, 12, 31)},
    )

    term2 = get_or_create(
        db, AcademicTerm, {"academic_year": "2026-2027", "semester": 2},
        {"start_date": date(2027, 1, 1), "end_date": date(2027, 5, 31)},
    )

    course_specs = [
        ("CS2301", "Data Structures", Decimal("4.0")),
        ("CS2302", "Database Management Systems", Decimal("3.0")),
        ("CS2303", "Operating Systems", Decimal("3.0")),
        ("CS2304", "Computer Networks", Decimal("3.0")),
    ]
    courses = [
        get_or_create(db, Course, {"course_code": code},
                      {"course_name": name, "credits": credits})
        for code, name, credits in course_specs
    ]

    programme = programmes["B.E. Computer Science and Engineering"]
    department = departments["Computer Science and Engineering"]
    student_password = os.getenv("MOCK_STUDENT_PASSWORD", "StudentDemo@123")
    for i in range(1, 6):
        username = f"demo.student{i:02d}"
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            user = User(username=username, password_hash=hash_password(student_password))
            db.add(user)
            db.flush()
        user_role = db.get(UserRole, (user.user_id, roles["student"].role_id))
        if user_role is None:
            db.add(UserRole(user_id=user.user_id, role_id=roles["student"].role_id))

        register = f"MOCK2026CSE{i:03d}"
        student = get_or_create(
            db, Student, {"register_number": register},
            {"user_id": user.user_id, "full_name": f"Demo Student {i:02d}",
             "department_id": department.department_id,
             "programme_id": programme.programme_id,
             "admission_year": 2026, "status": "active"},
        )
        # Keep the student-user relationship consistent on repeated seed runs.
        if student.user_id is None:
            student.user_id = user.user_id

        for term in (term1, term2):
            assert term.start_date is not None
            for course in courses:
                enrollment = get_or_create(
                    db, CourseEnrollment,
                    {"student_id": student.student_id, "course_id": course.course_id, "term_id": term.term_id},
                )
                # 10 deterministic sample class dates per course/term.
                for day_index in range(10):
                    class_day = term.start_date + timedelta(days=day_index * 7)
                    status = "absent" if (i + day_index + course.course_id) % 7 == 0 else "present"
                    get_or_create(
                        db, AttendanceRecord,
                        {"enrollment_id": enrollment.enrollment_id, "class_date": class_day},
                        {"attendance_status": status},
                    )
                get_or_create(
                    db, ExamResult,
                    {"enrollment_id": enrollment.enrollment_id, "exam_type": "Internal Assessment 1"},
                    {"marks_obtained": Decimal(70 + ((i + course.course_id) % 26)),
                     "maximum_marks": Decimal("100"), "grade": "A", "result_status": "published"},
                )
            get_or_create(
                db, FeeRecord,
                {"student_id": student.student_id, "term_id": term.term_id, "fee_type": "Tuition Fee"},
                {"amount_due": Decimal("50000.00"),
                 "amount_paid": Decimal("30000.00") if i % 2 else Decimal("50000.00"),
                 "due_date": term.start_date + timedelta(days=30),
                 "status": "partial" if i % 2 else "paid"},
            )


def main():
    with SessionLocal() as db:
        try:
            seed(db)
            db.commit()
            print("Mock data seeded successfully.")
            print("DEMO ONLY: usernames demo.student01 through demo.student05")
            print("Password is the MOCK_STUDENT_PASSWORD value from .env.")
        except Exception:
            db.rollback()
            raise


if __name__ == "__main__":
    main()
