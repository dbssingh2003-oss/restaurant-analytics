import io

import numpy as np
import pytest
import joblib

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from sklearn.linear_model import LinearRegression

from app.core.database import Base
from app.models.restaurant import Restaurant
from app.models.model_version import ModelVersion
from app.services import model_registry


@pytest.fixture
def cloud_registry_environment(monkeypatch):
    """Create an isolated PostgreSQL-like test environment using SQLite."""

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

    db = TestingSessionLocal()

    restaurant_a = Restaurant(
        restaurant_name="Cloud Restaurant A",
        owner_email="cloud-a@example.com",
        password_hash="test-hash",
    )

    restaurant_b = Restaurant(
        restaurant_name="Cloud Restaurant B",
        owner_email="cloud-b@example.com",
        password_hash="test-hash",
    )

    db.add_all([restaurant_a, restaurant_b])
    db.commit()

    db.refresh(restaurant_a)
    db.refresh(restaurant_b)

    # Enable cloud mode only for this isolated test.
    monkeypatch.setattr(
        model_registry,
        "STORAGE_BACKEND",
        "supabase",
    )

    objects = {}
    calls = {
        "uploads": [],
        "downloads": [],
        "deletes": [],
    }

    def fake_upload(
        object_path,
        content,
        content_type,
        upsert=False,
    ):
        if object_path in objects and not upsert:
            raise OSError("Object already exists.")

        objects[object_path] = bytes(content)

        calls["uploads"].append(object_path)

    def fake_download(object_path):
        calls["downloads"].append(object_path)

        if object_path not in objects:
            raise FileNotFoundError(
                "Cloud model artifact not found."
            )

        return objects[object_path]

    def fake_delete(object_path):
        calls["deletes"].append(object_path)

        if object_path not in objects:
            raise FileNotFoundError(
                "Cloud model artifact not found."
            )

        del objects[object_path]

    monkeypatch.setattr(
        model_registry,
        "upload_storage_object",
        fake_upload,
    )

    monkeypatch.setattr(
        model_registry,
        "download_storage_object",
        fake_download,
    )

    monkeypatch.setattr(
        model_registry,
        "delete_storage_object",
        fake_delete,
    )

    try:
        yield (
            db,
            restaurant_a,
            restaurant_b,
            objects,
            calls,
        )

    finally:
        db.close()
        test_engine.dispose()


def create_model(offset=0):
    """Create a fitted regression model."""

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
    db,
    restaurant_id,
    offset=0,
):
    """Save one cloud model version."""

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
        db=db,
    )


def test_cloud_save_model_uploads_artifact(
    cloud_registry_environment,
):
    db, restaurant, _, objects, calls = (
        cloud_registry_environment
    )

    result = save_sample_model(
        db,
        restaurant.restaurant_id,
    )

    object_path = (
        f"models/{restaurant.restaurant_id}/model_v1.joblib"
    )

    assert result["version"] == 1
    assert result["model_name"] == "linear_regression"

    assert object_path in objects
    assert object_path in calls["uploads"]

    assert result["artifact"] == "model_v1.joblib"

    assert len(
        db.scalars(select(ModelVersion)).all()
    ) == 1


def test_cloud_load_latest_model(
    cloud_registry_environment,
):
    db, restaurant, _, objects, calls = (
        cloud_registry_environment
    )

    save_sample_model(
        db,
        restaurant.restaurant_id,
        offset=0,
    )

    save_sample_model(
        db,
        restaurant.restaurant_id,
        offset=100,
    )

    result = model_registry.load_model_for_restaurant(
        restaurant_id=restaurant.restaurant_id,
        db=db,
    )

    assert result["metadata"]["version"] == 2

    prediction = result["model"].predict(
        np.array([[5]])
    )

    assert prediction[0] == pytest.approx(150.0)

    assert len(calls["downloads"]) == 1


def test_cloud_load_specific_model_version(
    cloud_registry_environment,
):
    db, restaurant, _, _, _ = cloud_registry_environment

    save_sample_model(
        db,
        restaurant.restaurant_id,
        offset=0,
    )

    save_sample_model(
        db,
        restaurant.restaurant_id,
        offset=100,
    )

    result = model_registry.load_model_for_restaurant(
        restaurant_id=restaurant.restaurant_id,
        version=1,
        db=db,
    )

    assert result["metadata"]["version"] == 1

    prediction = result["model"].predict(
        np.array([[5]])
    )

    assert prediction[0] == pytest.approx(50.0)


def test_cloud_model_versions_are_restaurant_specific(
    cloud_registry_environment,
):
    db, restaurant_a, restaurant_b, _, _ = (
        cloud_registry_environment
    )

    save_sample_model(
        db,
        restaurant_a.restaurant_id,
    )

    save_sample_model(
        db,
        restaurant_a.restaurant_id,
        offset=100,
    )

    save_sample_model(
        db,
        restaurant_b.restaurant_id,
    )

    versions_a = model_registry.list_model_versions(
        restaurant_a.restaurant_id,
        db=db,
    )

    versions_b = model_registry.list_model_versions(
        restaurant_b.restaurant_id,
        db=db,
    )

    assert len(versions_a) == 2
    assert len(versions_b) == 1

    assert versions_a[0]["version"] == 1
    assert versions_a[1]["version"] == 2

    assert versions_b[0]["version"] == 1


def test_cloud_latest_metadata(
    cloud_registry_environment,
):
    db, restaurant, _, _, _ = cloud_registry_environment

    assert model_registry.get_latest_model_metadata(
        restaurant.restaurant_id,
        db=db,
    ) is None

    save_sample_model(
        db,
        restaurant.restaurant_id,
    )

    save_sample_model(
        db,
        restaurant.restaurant_id,
        offset=100,
    )

    result = model_registry.get_latest_model_metadata(
        restaurant.restaurant_id,
        db=db,
    )

    assert result["version"] == 2
    assert result["model_name"] == "linear_regression"
    assert result["metrics"]["mae"] == pytest.approx(125.5)


def test_cloud_upload_is_cleaned_when_database_commit_fails(
    cloud_registry_environment,
    monkeypatch,
):
    db, restaurant, _, objects, calls = (
        cloud_registry_environment
    )

    def failing_commit():
        raise RuntimeError("Simulated database failure.")

    monkeypatch.setattr(
        db,
        "commit",
        failing_commit,
    )

    with pytest.raises(RuntimeError):
        save_sample_model(
            db,
            restaurant.restaurant_id,
        )

    assert len(calls["uploads"]) == 1
    assert len(calls["deletes"]) == 1
    assert objects == {}

    import numpy as np

def test_cloud_missing_artifact_fails(
    cloud_registry_environment,
):
    db, restaurant, _, objects, _ = (
        cloud_registry_environment
    )

    save_sample_model(
        db,
        restaurant.restaurant_id,
    )

    object_path = (
        f"models/{restaurant.restaurant_id}/model_v1.joblib"
    )

    # Simulate an artifact that has disappeared from cloud storage.
    assert object_path in objects
    del objects[object_path]

    with pytest.raises(FileNotFoundError):
        model_registry.load_model_for_restaurant(
            restaurant.restaurant_id,
            db=db,
        )
