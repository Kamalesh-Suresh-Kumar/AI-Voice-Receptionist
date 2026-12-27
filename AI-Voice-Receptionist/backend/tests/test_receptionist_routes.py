
import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.services.public_info_service import PublicInfoService


RECEPTIONIST_ENDPOINTS = [
    "/api/receptionist/departments",
    "/api/receptionist/faculty?department_id=7",
    "/api/receptionist/programmes?department_id=7",
    "/api/receptionist/facilities",
    "/api/receptionist/admissions?academic_year=2027",
    "/api/receptionist/faqs?category=hostel&language=en",
]


def override_db():
    yield None


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = override_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def mock_public_services(monkeypatch):
    methods = [
        "get_departments",
        "get_faculty",
        "get_programmes",
        "get_facilities",
        "get_admissions",
        "get_faqs",
    ]

    for method_name in methods:
        monkeypatch.setattr(
            PublicInfoService,
            method_name,
            staticmethod(lambda *args, **kwargs: []),
        )


def set_authenticated_role(role: str):
    def override_current_user():
        return {
            "user_id": 1,
            "username": f"demo.{role}",
            "roles": [role],
        }

    app.dependency_overrides[get_current_user] = override_current_user


@pytest.mark.parametrize("endpoint", RECEPTIONIST_ENDPOINTS)
def test_receptionist_can_access_all_endpoints(
    client, mock_public_services, endpoint
):
    set_authenticated_role("receptionist")

    response = client.get(endpoint)

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("endpoint", RECEPTIONIST_ENDPOINTS)
def test_admin_can_access_all_endpoints(
    client, mock_public_services, endpoint
):
    set_authenticated_role("admin")

    response = client.get(endpoint)

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("endpoint", RECEPTIONIST_ENDPOINTS)
def test_student_cannot_access_receptionist_endpoints(
    client, mock_public_services, endpoint
):
    set_authenticated_role("student")

    response = client.get(endpoint)

    assert response.status_code == 403


@pytest.mark.parametrize("endpoint", RECEPTIONIST_ENDPOINTS)
def test_unauthenticated_user_cannot_access_endpoints(
    client, mock_public_services, endpoint
):
    response = client.get(endpoint)

    assert response.status_code == 401


@pytest.mark.parametrize("endpoint", RECEPTIONIST_ENDPOINTS)
def test_invalid_token_is_rejected(
    client, mock_public_services, endpoint
):
    response = client.get(
        endpoint,
        headers={"Authorization": "Bearer invalid.token.value"},
    )

    assert response.status_code == 401
