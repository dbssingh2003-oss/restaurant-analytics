
import numpy as np
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sklearn.linear_model import LinearRegression

from app.main import app
from app.core.database import Base, get_db
from app.services import model_registry


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create isolated database and model storage for API tests."""

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-model-api-123456789",
    )

    monkeypatch.setattr(
        model_registry,
        "MODEL_STORAGE_DIR",
        tmp_path / "models",
    )

    database_path = tmp_path / "test_model_api.db"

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

    test_client = TestClient(app)

    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def register_and_get_token(
    client,
    email="owner@example.com",
):
    """Register a restaurant and return its JWT."""

    response = client.post(
        "/api/v1/auth/register",
        json={
            "restaurant_name": "Test Restaurant",
            "owner_email": email,
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 201

    return response.json()["access_token"]


def create_model(offset=0):
    """Create a fitted regression model for registry testing."""

    X = np.array([
        [1],
        [2],
        [3],
        [4],
    ])

    y = np.array([
        10 + offset,
        20 + offset,
        30 + offset,
        40 + offset,
    ])

    model = LinearRegression()
    model.fit(X, y)

    return model


def save_sample_model(
    restaurant_id,
    offset=0,
):
    """Save one restaurant-specific model version."""

    return model_registry.save_model_for_restaurant(
        restaurant_id=restaurant_id,
        model=create_model(offset),
        model_name="linear_regression",
        metrics={
            "mae": 125.5,
            "rmse": 150.25,
            "r2": 0.85,
        },
        historical_days=90,
        training_samples=83,
    )


def test_list_model_versions_returns_all_versions(client):
    token = register_and_get_token(client)

    restaurant_id = "unused"

    # Use the restaurant identity returned by the token.
    from app.core.security import decode_access_token

    restaurant_id = decode_access_token(token)["sub"]

    save_sample_model(restaurant_id)
    save_sample_model(restaurant_id, offset=100)

    response = client.get(
        "/api/v1/models/versions",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["restaurant_id"] == restaurant_id
    assert data["latest_version"] == 2
    assert len(data["versions"]) == 2

    assert data["versions"][0]["version"] == 1
    assert data["versions"][1]["version"] == 2


def test_list_model_versions_for_new_restaurant(client):
    token = register_and_get_token(client)

    response = client.get(
        "/api/v1/models/versions",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["latest_version"] == 0
    assert data["versions"] == []


def test_get_latest_model_metadata(client):
    token = register_and_get_token(client)

    from app.core.security import decode_access_token

    restaurant_id = decode_access_token(token)["sub"]

    save_sample_model(restaurant_id)
    save_sample_model(restaurant_id, offset=100)

    response = client.get(
        "/api/v1/models/latest",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["version"] == 2
    assert data["model_name"] == "linear_regression"
    assert data["historical_days"] == 90
    assert data["training_samples"] == 83
    assert data["metrics"]["mae"] == pytest.approx(125.5)


def test_get_latest_model_for_new_restaurant(client):
    token = register_and_get_token(client)

    response = client.get(
        "/api/v1/models/latest",
        headers={
            "Authorization": f"Bearer {token}"
        },
    )

    assert response.status_code == 200
    assert response.json() is None


def test_model_versions_require_authentication(client):
    response = client.get(
        "/api/v1/models/versions"
    )

    assert response.status_code == 401


def test_latest_model_requires_authentication(client):
    response = client.get(
        "/api/v1/models/latest"
    )

    assert response.status_code == 401


def test_model_versions_are_isolated_between_restaurants(client):
    token_a = register_and_get_token(
        client,
        email="restaurant.a@example.com",
    )

    token_b = register_and_get_token(
        client,
        email="restaurant.b@example.com",
    )

    from app.core.security import decode_access_token

    restaurant_a_id = decode_access_token(token_a)["sub"]
    restaurant_b_id = decode_access_token(token_b)["sub"]

    save_sample_model(restaurant_a_id)
    save_sample_model(restaurant_a_id, offset=100)
    save_sample_model(restaurant_b_id)

    response_a = client.get(
        "/api/v1/models/versions",
        headers={
            "Authorization": f"Bearer {token_a}"
        },
    )

    response_b = client.get(
        "/api/v1/models/versions",
        headers={
            "Authorization": f"Bearer {token_b}"
        },
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    assert len(response_a.json()["versions"]) == 2
    assert len(response_b.json()["versions"]) == 1

    assert response_a.json()["latest_version"] == 2
    assert response_b.json()["latest_version"] == 1
