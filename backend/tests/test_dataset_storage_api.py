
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
    """Create an isolated database and dataset storage directory."""

    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-for-dataset-storage-api-123456789",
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
            "restaurant_name": "Dataset API Restaurant",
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
            "file": ("sales.csv", CSV_CONTENT, "text/csv"),
        },
    )


def test_upload_dataset(client):
    token = register_restaurant(client, "upload@example.com")

    response = upload_csv(client, token)

    assert response.status_code == 201

    data = response.json()

    assert data["dataset_id"].startswith("data_")
    assert data["original_filename"] == "sales.csv"
    assert data["row_count"] == 2
    assert data["column_count"] == 4
    assert data["file_size_bytes"] == len(CSV_CONTENT)


def test_upload_rejects_invalid_dataset(client):
    token = register_restaurant(client, "invalid@example.com")

    response = client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "invalid.csv",
                b"order_id,order_date,quantity\n"
                b"101,2026-01-01,2\n",
                "text/csv",
            ),
        },
    )

    assert response.status_code == 422


def test_list_datasets(client):
    token = register_restaurant(client, "list@example.com")

    upload_response = upload_csv(client, token)

    assert upload_response.status_code == 201

    response = client.get(
        "/api/v1/datasets",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["original_filename"] == "sales.csv"


def test_get_dataset_details(client):
    token = register_restaurant(client, "details@example.com")

    upload_response = upload_csv(client, token)

    dataset_id = upload_response.json()["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["dataset_id"] == dataset_id


def test_get_unknown_dataset_returns_404(client):
    token = register_restaurant(client, "unknown@example.com")

    response = client.get(
        "/api/v1/datasets/data_unknown",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


def test_delete_dataset(client):
    token = register_restaurant(client, "delete@example.com")

    upload_response = upload_csv(client, token)

    dataset_id = upload_response.json()["dataset_id"]

    response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 204

    details_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert details_response.status_code == 404


def test_restaurants_cannot_access_each_others_datasets(client):
    owner_token = register_restaurant(
        client,
        "owner@example.com",
    )

    another_token = register_restaurant(
        client,
        "another@example.com",
    )

    upload_response = upload_csv(client, owner_token)

    dataset_id = upload_response.json()["dataset_id"]

    details_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers={"Authorization": f"Bearer {another_token}"},
    )

    assert details_response.status_code == 404

    delete_response = client.delete(
        f"/api/v1/datasets/{dataset_id}",
        headers={"Authorization": f"Bearer {another_token}"},
    )

    assert delete_response.status_code == 404

    owner_response = client.get(
        f"/api/v1/datasets/{dataset_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )

    assert owner_response.status_code == 200


def test_dataset_endpoints_require_authentication(client):
    response = client.get("/api/v1/datasets")

    assert response.status_code == 401

    response = client.post(
        "/api/v1/datasets/upload",
        files={
            "file": ("sales.csv", CSV_CONTENT, "text/csv"),
        },
    )

    assert response.status_code == 401

    response = client.get(
        "/api/v1/datasets/data_unknown/download",
    )

    assert response.status_code == 401


# --------------------------------------------------
# DATASET DOWNLOAD TESTS
# --------------------------------------------------

def test_download_dataset_returns_original_csv(client):
    token = register_restaurant(
        client,
        "download@example.com",
    )

    upload_response = upload_csv(client, token)

    assert upload_response.status_code == 201

    dataset_id = upload_response.json()["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/download",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.content == CSV_CONTENT
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="sales.csv"' in response.headers[
        "content-disposition"
    ]


def test_download_dataset_returns_404_when_file_is_missing(client):
    token = register_restaurant(
        client,
        "missing-file@example.com",
    )

    upload_response = upload_csv(client, token)

    assert upload_response.status_code == 201

    dataset_id = upload_response.json()["dataset_id"]

    stored_files = list(
        dataset_storage.DATASET_STORAGE_DIR.rglob("*.csv")
    )

    assert len(stored_files) == 1

    stored_files[0].unlink()

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/download",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


def test_restaurants_cannot_download_each_others_datasets(client):
    owner_token = register_restaurant(
        client,
        "download-owner@example.com",
    )

    another_token = register_restaurant(
        client,
        "download-another@example.com",
    )

    upload_response = upload_csv(client, owner_token)

    assert upload_response.status_code == 201

    dataset_id = upload_response.json()["dataset_id"]

    unauthorized_response = client.get(
        f"/api/v1/datasets/{dataset_id}/download",
        headers={"Authorization": f"Bearer {another_token}"},
    )

    assert unauthorized_response.status_code == 404

    owner_response = client.get(
        f"/api/v1/datasets/{dataset_id}/download",
        headers={"Authorization": f"Bearer {owner_token}"},
    )

    assert owner_response.status_code == 200
    assert owner_response.content == CSV_CONTENT
