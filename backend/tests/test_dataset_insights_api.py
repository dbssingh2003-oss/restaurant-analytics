
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db
from app.services import dataset_storage

CSV_CONTENT = (
    b"order_id,order_date,quantity,unit_price\n"
    b"101,2026-01-01,2,150\n"
    b"102,2026-01-02,3,200\n"
)

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-dataset-insights-api-123456789",
    )

    test_engine = create_engine(
        "sqlite://",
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

    storage_directory = tmp_path / "datasets"
    monkeypatch.setattr(
        dataset_storage,
        "DATASET_STORAGE_DIR",
        storage_directory,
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

def register_restaurant(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "restaurant_name": "Insights Test Restaurant",
            "owner_email": email,
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 201
    return response.json()["access_token"]

def upload_csv(client, token):
    return client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "sales.csv",
                CSV_CONTENT,
                "text/csv",
            )
        },
    )

def test_get_dataset_insights(client):
    token = register_restaurant(client, "insights@example.com")

    upload_response = upload_csv(client, token)
    assert upload_response.status_code in (200, 201)

    dataset_id = upload_response.json()["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/insights",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["overview"]["dataset_id"] == dataset_id
    assert data["overview"]["filename"] == "sales.csv"
    assert data["overview"]["row_count"] == 2
    assert data["overview"]["column_count"] == 4

    assert data["date_range"]["first_order_date"] == "2026-01-01"
    assert data["date_range"]["last_order_date"] == "2026-01-02"

    assert data["revenue"]["total_revenue"] == 900
    assert data["revenue"]["total_quantity"] == 5
    assert data["revenue"]["total_orders"] == 2
    assert data["revenue"]["average_order_value"] == 450

    assert data["data_quality"]["total_missing_values"] == 0
    assert data["data_quality"]["total_invalid_values"] == 0
    assert data["data_quality"]["status"] == "good"

def test_dataset_insights_require_authentication(client):
    response = client.get(
        "/api/v1/datasets/unknown-dataset/insights"
    )

    assert response.status_code == 401

def test_restaurants_cannot_access_each_others_insights(client):
    owner_token = register_restaurant(client, "owner@example.com")
    other_token = register_restaurant(client, "other@example.com")

    upload_response = upload_csv(client, owner_token)
    assert upload_response.status_code in (200, 201)

    dataset_id = upload_response.json()["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/insights",
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert response.status_code == 404

def test_dataset_insights_returns_404_for_unknown_dataset(client):
    token = register_restaurant(client, "unknown@example.com")

    response = client.get(
        "/api/v1/datasets/nonexistent-dataset/insights",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404

def test_dataset_insights_returns_404_when_file_is_missing(client):
    token = register_restaurant(client, "missingfile@example.com")

    upload_response = upload_csv(client, token)
    assert upload_response.status_code in (200, 201)

    dataset_id = upload_response.json()["dataset_id"]

    csv_files = list(
        dataset_storage.DATASET_STORAGE_DIR.rglob("*.csv")
    )
    assert csv_files

    csv_files[0].unlink()

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/insights",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404