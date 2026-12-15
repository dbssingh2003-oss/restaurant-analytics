
from datetime import date, timedelta

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated database for analytics API tests."""

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-analytics-api-123456789",
    )

    database_path = tmp_path / "test_analytics.db"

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
            "restaurant_name": "Analytics Test Restaurant",
            "owner_email": "analytics.owner@example.com",
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 201

    return response.json()["access_token"]


def test_analytics_api_with_valid_csv(client):
    token = register_and_get_token(client)

    csv_content = (
        b"order_id,order_date,quantity,unit_price\n"
        b"101,2026-01-01,2,150\n"
        b"102,2026-01-02,3,200\n"
        b"103,2026-01-03,1,100\n"
        b"104,2026-01-04,5,250\n"
        b"105,2026-01-05,2,300\n"
    )

    response = client.post(
        "/api/v1/analytics",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "restaurant_sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_revenue"] == 2850
    assert result["order_count"] == 5
    assert result["average_order_value"] == 570
    assert len(result["daily_revenue"]) == 5


def test_analytics_api_rejects_invalid_dataset(client):
    token = register_and_get_token(client)

    csv_content = (
        b"order_id,order_date,quantity\n"
        b"101,2026-01-01,2\n"
    )

    response = client.post(
        "/api/v1/analytics",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "invalid_sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 422

    result = response.json()

    assert (
        "unit_price"
        in result["detail"]["missing_columns"]
    )


def test_analytics_api_rejects_future_order_date(client):
    token = register_and_get_token(client)

    future_date = (
        date.today() + timedelta(days=1)
    ).isoformat()

    csv_content = (
        "order_id,order_date,quantity,unit_price\n"
        f"101,{future_date},2,150\n"
    ).encode("utf-8")

    response = client.post(
        "/api/v1/analytics",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "future_sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 422

    errors = response.json()["detail"]["errors"]

    assert any(
        "future" in error.lower()
        for error in errors
    )


def test_analytics_api_rejects_blank_order_id(client):
    token = register_and_get_token(client)

    csv_content = (
        b"order_id,order_date,quantity,unit_price\n"
        b"   ,2026-01-01,2,150\n"
    )

    response = client.post(
        "/api/v1/analytics",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "blank_order_id.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 422

    errors = response.json()["detail"]["errors"]

    assert any(
        "order_id" in error.lower()
        for error in errors
    )


def test_analytics_api_requires_authentication(client):
    csv_content = (
        b"order_id,order_date,quantity,unit_price\n"
        b"101,2026-01-01,2,150\n"
    )

    response = client.post(
        "/api/v1/analytics",
        files={
            "file": (
                "restaurant_sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 401
