
import pandas as pd
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db
from app.services import dataset_storage, model_registry


DATASET_CSV = (
    b"order_id,order_date,quantity,unit_price\n"
    b"101,2026-01-01,2,150\n"
    b"102,2026-01-02,3,200\n"
)


@pytest.fixture
def cloud_environment(tmp_path, monkeypatch):
    """Run API integration tests with isolated SQLite and fake cloud storage."""

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-cloud-api-integration-123456",
    )

    objects = {}

    def fake_upload(
        object_path,
        content,
        content_type,
        upsert=False,
    ):
        if object_path in objects and not upsert:
            raise OSError("Object already exists.")

        objects[object_path] = content

    def fake_download(object_path):
        if object_path not in objects:
            raise FileNotFoundError("Cloud object not found.")

        return objects[object_path]

    def fake_delete(object_path):
        if object_path not in objects:
            raise FileNotFoundError("Cloud object not found.")

        del objects[object_path]

    # Enable cloud-storage code paths without contacting Supabase.
    monkeypatch.setattr(
        dataset_storage,
        "STORAGE_BACKEND",
        "supabase",
    )
    monkeypatch.setattr(
        model_registry,
        "STORAGE_BACKEND",
        "supabase",
    )

    # Keep downloaded dataset files inside the temporary test directory.
    monkeypatch.setattr(
        dataset_storage,
        "REMOTE_CACHE_DIR",
        tmp_path / "remote_cache" / "datasets",
    )

    # Replace cloud operations in both services with the same fake store.
    for module in (dataset_storage, model_registry):
        monkeypatch.setattr(
            module,
            "upload_storage_object",
            fake_upload,
        )
        monkeypatch.setattr(
            module,
            "download_storage_object",
            fake_download,
        )
        monkeypatch.setattr(
            module,
            "delete_storage_object",
            fake_delete,
        )

    # Use an isolated in-memory SQLite database.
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

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield {
                "client": test_client,
                "objects": objects,
            }
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()


def register_restaurant(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "restaurant_name": "Cloud Integration Restaurant",
            "owner_email": email,
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 201

    return response.json()["access_token"]


def create_sales_csv(days=45):
    """Create historical transaction data for revenue forecasting."""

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
            f"ORDER-{index + 1}"
            for index in range(days)
        ],
        "order_date": dates,
        "quantity": [1] * days,
        "unit_price": [
            1000 + (index * 20) + ((index % 7) * 50)
            for index in range(days)
        ],
    })

    return data.to_csv(index=False).encode("utf-8")


def test_cloud_dataset_upload_download_insights_and_delete(
    cloud_environment,
):
    client = cloud_environment["client"]
    objects = cloud_environment["objects"]

    token = register_restaurant(
        client,
        "cloud-dataset@example.com",
    )

    headers = {
        "Authorization": f"Bearer {token}",
    }

    # Upload a dataset through the real API.
    upload_response = client.post(
        "/api/v1/datasets/upload",
        headers=headers,
        files={
            "file": (
                "sales.csv",
                DATASET_CSV,
                "text/csv",
            ),
        },
    )

    assert upload_response.status_code == 201

    dataset_id = upload_response.json()["dataset_id"]

    # The CSV must be stored in the mocked cloud object store.
    assert len(objects) == 1

    object_path = next(iter(objects))

    assert object_path.endswith(".csv")
    assert objects[object_path] == DATASET_CSV

    # Download must return the original uploaded CSV.
    download_response = client.get(
        f"/api/v1/datasets/{dataset_id}/download",
        headers=headers,
    )

    assert download_response.status_code == 200
    assert download_response.content == DATASET_CSV

    # Insights must read the downloaded cloud dataset.
    insights_response = client.get(
        f"/api/v1/datasets/{dataset_id}/insights",
        headers=headers,
    )

    assert insights_response.status_code == 200
    assert insights_response.json()["overview"]["dataset_id"] == dataset_id

    # Delete must remove both the database record and cloud object.
    delete_response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert delete_response.status_code == 204
    assert objects == {}

    details_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers=headers,
    )

    assert details_response.status_code == 404


def test_cloud_dataset_isolation_between_restaurants(
    cloud_environment,
):
    client = cloud_environment["client"]

    first_token = register_restaurant(
        client,
        "cloud-owner-one@example.com",
    )

    second_token = register_restaurant(
        client,
        "cloud-owner-two@example.com",
    )

    upload_response = client.post(
        "/api/v1/datasets/upload",
        headers={
            "Authorization": f"Bearer {first_token}",
        },
        files={
            "file": (
                "private-sales.csv",
                DATASET_CSV,
                "text/csv",
            ),
        },
    )

    assert upload_response.status_code == 201

    dataset_id = upload_response.json()["dataset_id"]

    # Another restaurant must not download this dataset.
    download_response = client.get(
        f"/api/v1/datasets/{dataset_id}/download",
        headers={
            "Authorization": f"Bearer {second_token}",
        },
    )

    assert download_response.status_code == 404

    # Another restaurant must not access its insights either.
    insights_response = client.get(
        f"/api/v1/datasets/{dataset_id}/insights",
        headers={
            "Authorization": f"Bearer {second_token}",
        },
    )

    assert insights_response.status_code == 404


def test_cloud_prediction_creates_and_reuses_model_versions(
    cloud_environment,
):
    client = cloud_environment["client"]
    objects = cloud_environment["objects"]

    token = register_restaurant(
        client,
        "cloud-model@example.com",
    )

    headers = {
        "Authorization": f"Bearer {token}",
    }

    csv_content = create_sales_csv()

    # First prediction trains and saves a cloud model.
    prediction_response = client.post(
        "/api/v1/predictions/revenue",
        params={
            "forecast_days": 7,
            "retrain": "true",
        },
        headers=headers,
        files={
            "file": (
                "restaurant_sales.csv",
                csv_content,
                "text/csv",
            ),
        },
    )

    assert prediction_response.status_code == 200

    # The model artifact must be saved in mocked cloud storage.
    model_objects = [
        path for path in objects
        if path.startswith("models/")
    ]

    assert len(model_objects) == 1

    # Verify model-version API.
    versions_response = client.get(
        "/api/v1/models/versions",
        headers=headers,
    )

    assert versions_response.status_code == 200

    versions_data = versions_response.json()

    assert versions_data["latest_version"] == 1
    assert len(versions_data["versions"]) == 1

    # Verify latest model metadata API.
    latest_response = client.get(
        "/api/v1/models/latest",
        headers=headers,
    )

    assert latest_response.status_code == 200
    assert latest_response.json()["version"] == 1

    # Reuse the existing cloud model without creating a new version.
    reuse_response = client.post(
        "/api/v1/predictions/revenue",
        params={
            "forecast_days": 7,
            "retrain": "false",
        },
        headers=headers,
        files={
            "file": (
                "restaurant_sales.csv",
                csv_content,
                "text/csv",
            ),
        },
    )

    assert reuse_response.status_code == 200

    versions_after_reuse = client.get(
        "/api/v1/models/versions",
        headers=headers,
    )

    assert versions_after_reuse.status_code == 200
    assert versions_after_reuse.json()["latest_version"] == 1
    assert len(versions_after_reuse.json()["versions"]) == 1
