
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated database for dataset API tests."""

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-dataset-api-123456789",
    )

    database_path = tmp_path / "test_dataset.db"

    test_engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def register_and_get_token(client):
    """Register a restaurant and return its JWT."""

    response = client.post(
        "/api/v1/auth/register",
        json={
            "restaurant_name": "Dataset Test Restaurant",
            "owner_email": "dataset.owner@example.com",
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 201

    return response.json()["access_token"]


def test_valid_csv_upload(client):
    token = register_and_get_token(client)

    csv_content = (
        b"order_id,order_date,quantity,unit_price\n"
        b"101,2026-01-01,2,150\n"
        b"102,2026-01-02,3,200\n"
    )

    response = client.post(
        "/api/v1/datasets/validate",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["is_valid"] is True
    assert response.json()["row_count"] == 2


def test_csv_with_missing_column(client):
    token = register_and_get_token(client)

    csv_content = (
        b"order_id,order_date,quantity\n"
        b"101,2026-01-01,2\n"
    )

    response = client.post(
        "/api/v1/datasets/validate",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["is_valid"] is False

    assert (
        "unit_price"
        in response.json()["missing_columns"]
    )


def test_reject_non_csv_file(client):
    token = register_and_get_token(client)

    response = client.post(
        "/api/v1/datasets/validate",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "sales.txt",
                b"sample data",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400

    assert (
        response.json()["detail"]
        == "Please upload a CSV file."
    )


def test_dataset_validation_requires_authentication(client):
    response = client.post(
        "/api/v1/datasets/validate",
        files={
            "file": (
                "sales.csv",
                b"order_id,order_date,quantity,unit_price\n"
                b"101,2026-01-01,2,150\n",
                "text/csv",
            )
        },
    )

    assert response.status_code == 401
