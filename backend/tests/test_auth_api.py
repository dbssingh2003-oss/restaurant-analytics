
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated database and test client."""

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-restaurant-authentication-123456",
    )

    database_path = tmp_path / "test_auth.db"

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

    Base.metadata.create_all(
        bind=test_engine
    )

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


def register_restaurant(
    client,
    email="owner@example.com",
    password="StrongPass123!",
):
    """Helper function to register a restaurant."""

    return client.post(
        "/api/v1/auth/register",
        json={
            "restaurant_name": "Test Restaurant",
            "owner_email": email,
            "password": password,
        },
    )


def test_restaurant_registration(client):
    response = register_restaurant(client)

    assert response.status_code == 201

    data = response.json()

    assert data["restaurant"]["restaurant_name"] == (
        "Test Restaurant"
    )

    assert data["restaurant"]["owner_email"] == (
        "owner@example.com"
    )

    assert data["restaurant"]["restaurant_id"].startswith(
        "rest_"
    )

    assert data["token_type"] == "bearer"
    assert data["access_token"]

    assert "password_hash" not in data["restaurant"]


def test_registration_rejects_duplicate_email(client):
    first_response = register_restaurant(client)
    second_response = register_restaurant(client)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_restaurant_login(client):
    register_restaurant(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "owner_email": "owner@example.com",
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["restaurant"]["owner_email"] == (
        "owner@example.com"
    )


def test_login_rejects_wrong_password(client):
    register_restaurant(client)

    response = client.post(
        "/api/v1/auth/login",
        json={
            "owner_email": "owner@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_login_rejects_unknown_email(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "owner_email": "unknown@example.com",
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 401


def test_current_restaurant_returns_authenticated_account(client):
    registration = register_restaurant(client)

    token = registration.json()["access_token"]

    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["restaurant_name"] == "Test Restaurant"
    assert data["owner_email"] == "owner@example.com"


def test_current_restaurant_rejects_missing_token(client):
    response = client.get(
        "/api/v1/auth/me"
    )

    assert response.status_code == 401


def test_current_restaurant_rejects_invalid_token(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Bearer invalid-token"
        },
    )

    assert response.status_code == 401


def test_registration_rejects_short_password(client):
    response = register_restaurant(
        client,
        password="123",
    )

    assert response.status_code == 422


def test_registration_rejects_invalid_email(client):
    response = register_restaurant(
        client,
        email="invalid-email",
    )

    assert response.status_code == 422
