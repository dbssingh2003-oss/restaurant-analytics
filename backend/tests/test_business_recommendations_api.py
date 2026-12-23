import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.database import Base, get_db
from app.services import dataset_storage


CSV_CONTENT = """order_id,order_date,product_name,category,quantity,unit_price
1,2026-12-01,Pizza,Main Course,2,200
2,2026-12-02,Burger,Fast Food,1,100
3,2026-12-03,Pasta,Main Course,1,150
4,2026-12-04,Pizza,Main Course,1,200
"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "test-secret-key-that-is-at-least-32-characters-long",
    )

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    monkeypatch.setattr(
        dataset_storage,
        "DATASET_STORAGE_DIR",
        tmp_path,
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def register_restaurant(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "restaurant_name": "Recommendations Test Restaurant",
            "owner_email": email,
            "password": "StrongPass123!",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["access_token"]


def upload_csv(client, token):
    return client.post(
        "/api/v1/datasets/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "sales.csv",
                CSV_CONTENT.encode("utf-8"),
                "text/csv",
            )
        },
    )


def test_business_recommendations_returns_recommendations(client):
    token = register_restaurant(
        client,
        "recommendations@example.com",
    )

    upload_response = upload_csv(client, token)

    assert upload_response.status_code in (200, 201), upload_response.text

    dataset_id = upload_response.json()["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/recommendations",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text

    data = response.json()

    assert data["dataset_id"] == dataset_id
    assert data["filename"] == "sales.csv"
    assert data["total_recommendations"] > 0
    assert len(data["recommendations"]) == data["total_recommendations"]
    assert data["insights_summary"]
    assert data["limitations"]

    titles = [
        item["title"]
        for item in data["recommendations"]
    ]

    assert "Your highest-revenue product" in titles
    assert "Your leading revenue category" in titles


def test_business_recommendations_requires_authentication(client):
    response = client.get(
        "/api/v1/datasets/any-dataset/recommendations"
    )

    assert response.status_code == 401


def test_business_recommendations_rejects_other_restaurant_dataset(client):
    owner_token = register_restaurant(
        client,
        "owner@example.com",
    )

    other_token = register_restaurant(
        client,
        "other@example.com",
    )

    upload_response = upload_csv(client, owner_token)

    assert upload_response.status_code in (200, 201), upload_response.text

    dataset_id = upload_response.json()["dataset_id"]

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/recommendations",
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert response.status_code == 404


def test_business_recommendations_returns_404_for_unknown_dataset(client):
    token = register_restaurant(
        client,
        "unknown@example.com",
    )

    response = client.get(
        "/api/v1/datasets/nonexistent-dataset/recommendations",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


def test_business_recommendations_returns_404_when_file_is_missing(client):
    token = register_restaurant(
        client,
        "missingfile@example.com",
    )

    upload_response = upload_csv(client, token)

    assert upload_response.status_code in (200, 201), upload_response.text

    dataset_id = upload_response.json()["dataset_id"]

    csv_files = list(
        dataset_storage.DATASET_STORAGE_DIR.rglob("*.csv")
    )

    assert csv_files

    csv_files[0].unlink()

    response = client.get(
        f"/api/v1/datasets/{dataset_id}/recommendations",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404