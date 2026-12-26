# Phase II PostgreSQL implementation

This is an additive database layer for the AI Voice Receptionist project. It
keeps the existing ChromaDB/RAG implementation in place. It adds PostgreSQL
models for public college information and a **synthetic-only** student demo.

## What is included

- SQLAlchemy 2.x models under `backend/app/database/models/`.
- PostgreSQL connection/session factory in `backend/app/database/connection.py`.
- Alembic migration `0001_phase2`.
- Public read services and student attendance/fee summary services.
- `scripts/seed_mock_data.py`, an idempotent seed script with five synthetic
  students, CSE sample courses, attendance, fees and results.
- Small verified-public-fact seed content derived from the uploaded project
  knowledge-base files (department list, selected programmes, HOD names,
  library facts and FAQs). These records retain a source record and notes that
  they require re-verification before production.

## Requirements

The updated `requirements.txt` preserves the original dependencies and adds
SQLAlchemy, Psycopg 3, Alembic and python-dotenv.

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Create the local PostgreSQL database

Open `psql` as a PostgreSQL administrator and run:

```powershell
psql -U postgres -h localhost
```

```sql
CREATE ROLE AI_Voice_Receptionist_app WITH LOGIN PASSWORD 'moniKa@2005';
CREATE DATABASE AI_Voice_Receptionist OWNER AI_Voice_Receptionist_app;
```

Do not use the example password in a shared or deployed environment.

Copy `.env.example` to `.env`, then set `DATABASE_URL` to match the password
and local PostgreSQL host/port. Keep `.env` out of Git.

## Apply schema migrations

From the project root:

```powershell
alembic upgrade head
```

This creates the `student` schema and the Phase II tables. The migration does
not drop, reset or modify the ChromaDB `vectorstore` directory.

## Insert development data

```powershell
python -m scripts.seed_mock_data
```

The script is designed to be re-run without duplicating seeded rows. It prints
demo usernames `demo.student01` through `demo.student05`. Their shared demo
password is the value of `MOCK_STUDENT_PASSWORD` in `.env`.

**These accounts and all student names/register numbers/marks/attendance/fees
are fictional test data.** Do not represent them as real college records.
Change the demo passwords before a presentation if the environment is shared.

## Current service contracts

```python
from backend.app.database.connection import SessionLocal
from backend.app.services.public_data_service import PublicDataService
from backend.app.services.student_data_service import StudentDataService

with SessionLocal() as db:
    departments = PublicDataService.list_departments(db)

    # `authenticated_student_id` must come from verified server-side identity.
    attendance = StudentDataService.attendance_summary(
        db, authenticated_student_id=1
    )
    fees = StudentDataService.fee_summary(
        db, authenticated_student_id=1
    )
```

**Security note:** These service methods are not a login system. The calling
API must authenticate the user and resolve the student ID from the verified
session/token. Never accept a student ID or register number from the spoken
question as proof of identity. Do not expose student services to the public
query path. Production authentication, role enforcement, audit logging and
PostgreSQL Row-Level Security are follow-up work before real records are used.

## Data provenance and scope

The uploaded source files distinguish 20 department names from a separate
statement that there are 19 undergraduate programmes. The seed stores the
department list as departments; it does not infer that all departments are UG
programmes. Programme records are seeded only for programmes explicitly named
in the uploaded `official_rec_key_facts.txt` and the relevant department facts.

Admission cutoff facts in the uploaded key-facts file do not specify an
academic year, while the database requires one. Those cutoff values are
therefore deliberately not seeded until the year is verified. The `admission_cutoffs`
table is ready for reviewed data.

Student information was not present in the uploaded codebase; the student
records are synthetic and generated solely for project demonstration.

## Validation checklist

- [ ] PostgreSQL server is running.
- [ ] `alembic upgrade head` succeeds.
- [ ] `python -m scripts.seed_mock_data` succeeds twice without duplicate rows.
- [ ] Public department/programme/FAQ queries return data.
- [ ] Student attendance and fee summaries return values for a demo account.
- [ ] A public request cannot reach student services.
- [ ] Existing ChromaDB documents and Phase I RAG/voice tests remain unchanged.
