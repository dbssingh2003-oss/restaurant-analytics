
import pandas as pd
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db
from app.services import model_registry


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create an isolated database and model storage for API tests."""

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-prediction-api-123456789",
    )

    monkeypatch.setattr(
        model_registry,
        "MODEL_STORAGE_DIR",
        tmp_path / "models",
    )

    database_path = tmp_path / "test_prediction.db"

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
    """Register a restaurant and return its access token."""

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


def create_sales_csv(days: int = 45) -> str:
    """Create synthetic transaction-level restaurant data."""

    dates = pd.date_range(
        end=(
            pd.Timestamp.now().normalize()
            - pd.Timedelta(days=1)
        ),
        periods=days,
        freq="D",
    )

    data = pd.DataFrame({
        "order_id": [
            f"ORDER-{i + 1}"
            for i in range(days)
        ],
        "order_date": dates,
        "quantity": [1] * days,
        "unit_price": [
            1000 + (i * 20) + ((i % 7) * 50)
            for i in range(days)
        ],
    })

    return data.to_csv(index=False)


def upload_sales(
    client,
    token,
    csv_content,
    forecast_days=7,
    retrain=True,
    extra_params=None,
):
    """Send an authenticated revenue prediction request."""

    params = {
        "forecast_days": forecast_days,
        "retrain": str(retrain).lower(),
    }

    if extra_params:
        params.update(extra_params)

    return client.post(
        "/api/v1/predictions/revenue",
        params=params,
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


def test_revenue_prediction_requires_authentication(client):
    response = client.post(
        "/api/v1/predictions/revenue",
        params={"forecast_days": 7},
        files={
            "file": (
                "restaurant_sales.csv",
                create_sales_csv(),
                "text/csv",
            )
        },
    )

    assert response.status_code == 401


def test_revenue_prediction_trains_and_saves_model(client):
    token = register_and_get_token(client)

    response = upload_sales(
        client,
        token,
        create_sales_csv(days=45),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["restaurant_id"].startswith("rest_")

    assert data["selected_model"] in [
        "naive_last_value",
        "linear_regression",
        "random_forest",
    ]

    assert data["model_version"] == 1
    assert data["model_reused"] is False

    assert data["historical_days"] == 45
    assert data["training_samples"] == 38
    assert data["forecast_days"] == 7

    assert len(data["forecast"]) == 7


def test_revenue_prediction_reuses_saved_model(client):
    token = register_and_get_token(client)

    csv_content = create_sales_csv(days=45)

    first_response = upload_sales(
        client,
        token,
        csv_content,
        retrain=True,
    )

    assert first_response.status_code == 200

    second_response = upload_sales(
        client,
        token,
        csv_content,
        retrain=False,
    )

    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["model_version"] == 1
    assert second_data["model_version"] == 1

    assert second_data["model_reused"] is True

    assert (
        first_data["selected_model"]
        == second_data["selected_model"]
    )


def test_retraining_creates_new_model_version(client):
    token = register_and_get_token(client)

    csv_content = create_sales_csv(days=45)

    first_response = upload_sales(
        client,
        token,
        csv_content,
        retrain=True,
    )

    second_response = upload_sales(
        client,
        token,
        csv_content,
        retrain=True,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert first_response.json()["model_version"] == 1
    assert second_response.json()["model_version"] == 2


def test_different_restaurants_have_separate_models(client):
    token_a = register_and_get_token(
        client,
        email="restaurant.a@example.com",
    )

    token_b = register_and_get_token(
        client,
        email="restaurant.b@example.com",
    )

    csv_content = create_sales_csv(days=45)

    response_a = upload_sales(
        client,
        token_a,
        csv_content,
    )

    response_b = upload_sales(
        client,
        token_b,
        csv_content,
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    data_a = response_a.json()
    data_b = response_b.json()

    assert data_a["restaurant_id"] != data_b["restaurant_id"]

    assert data_a["model_version"] == 1
    assert data_b["model_version"] == 1


def test_client_cannot_override_restaurant_identity(client):
    token = register_and_get_token(client)

    response = upload_sales(
        client,
        token,
        create_sales_csv(days=45),
        extra_params={
            "restaurant_id": "restaurant_999",
        },
    )

    assert response.status_code == 200

    # An undeclared query parameter cannot change JWT identity.
    assert response.json()["restaurant_id"].startswith("rest_")


def test_revenue_prediction_supports_custom_forecast_days(client):
    token = register_and_get_token(client)

    response = upload_sales(
        client,
        token,
        create_sales_csv(days=45),
        forecast_days=14,
    )

    assert response.status_code == 200
    assert response.json()["forecast_days"] == 14
    assert len(response.json()["forecast"]) == 14


def test_revenue_prediction_rejects_insufficient_history(client):
    token = register_and_get_token(client)

    response = upload_sales(
        client,
        token,
        create_sales_csv(days=3),
    )

    assert response.status_code == 422
    assert (
        "Insufficient historical data"
        in response.json()["detail"]
    )


def test_revenue_prediction_rejects_missing_required_column(client):
    token = register_and_get_token(client)

    csv_content = (
        "order_date,quantity,unit_price\n"
        "2026-01-01,2,100\n"
        "2026-01-02,3,150\n"
    )

    response = upload_sales(
        client,
        token,
        csv_content,
    )

    assert response.status_code == 422


def test_revenue_prediction_rejects_non_csv_file(client):
    token = register_and_get_token(client)

    response = client.post(
        "/api/v1/predictions/revenue",
        headers={
            "Authorization": f"Bearer {token}"
        },
        files={
            "file": (
                "sales.txt",
                create_sales_csv(days=45),
                "text/plain",
            )
        },
    )

    assert response.status_code == 400


def test_revenue_prediction_rejects_invalid_forecast_horizon(client):
    token = register_and_get_token(client)

    response = upload_sales(
        client,
        token,
        create_sales_csv(days=45),
        forecast_days=31,
    )

    assert response.status_code == 422
