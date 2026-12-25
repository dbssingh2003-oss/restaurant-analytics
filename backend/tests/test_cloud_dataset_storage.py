import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.restaurant import Restaurant
from app.services import dataset_storage


CSV_CONTENT = (
    b"order_id,order_date,quantity,unit_price\n"
    b"101,2026-01-01,2,150\n"
    b"102,2026-01-02,3,200\n"
)


@pytest.fixture
def cloud_environment(tmp_path, monkeypatch):
    """Create an isolated database configured for cloud storage."""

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

    monkeypatch.setattr(
        dataset_storage,
        "STORAGE_BACKEND",
        "supabase",
    )

    monkeypatch.setattr(
        dataset_storage,
        "REMOTE_CACHE_DIR",
        tmp_path / "remote_cache",
    )

    db = TestingSessionLocal()

    restaurant = Restaurant(
        restaurant_name="Cloud Test Restaurant",
        owner_email="cloud-storage@example.com",
        password_hash="test-hash",
    )

    db.add(restaurant)
    db.commit()
    db.refresh(restaurant)

    try:
        yield db, restaurant

    finally:
        db.close()
        test_engine.dispose()


@pytest.fixture
def fake_cloud_storage(monkeypatch):
    """Simulate Supabase Storage without making network requests."""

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
        calls["uploads"].append({
            "path": object_path,
            "content_type": content_type,
            "upsert": upsert,
        })

        if object_path in objects and not upsert:
            raise OSError("Object already exists.")

        objects[object_path] = bytes(content)

    def fake_download(object_path):
        calls["downloads"].append(object_path)

        if object_path not in objects:
            raise FileNotFoundError(
                "Cloud object not found."
            )

        return objects[object_path]

    def fake_delete(object_path):
        calls["deletes"].append(object_path)

        if object_path not in objects:
            raise FileNotFoundError(
                "Cloud object not found."
            )

        del objects[object_path]

    monkeypatch.setattr(
        dataset_storage,
        "upload_storage_object",
        fake_upload,
    )

    monkeypatch.setattr(
        dataset_storage,
        "download_storage_object",
        fake_download,
    )

    monkeypatch.setattr(
        dataset_storage,
        "delete_storage_object",
        fake_delete,
    )

    return objects, calls


def create_cloud_dataset(db, restaurant):
    """Create a dataset using the cloud storage implementation."""

    return dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename="sales.csv",
        content=CSV_CONTENT,
        row_count=2,
        column_count=4,
    )


def test_cloud_save_dataset_uploads_file(
    cloud_environment,
    fake_cloud_storage,
):
    db, restaurant = cloud_environment
    objects, calls = fake_cloud_storage

    dataset = create_cloud_dataset(
        db,
        restaurant,
    )

    object_path = (
        f"{restaurant.restaurant_id}/"
        f"{dataset.stored_filename}"
    )

    assert dataset.dataset_id is not None
    assert dataset.original_filename == "sales.csv"
    assert dataset.file_size_bytes == len(CSV_CONTENT)

    assert objects[object_path] == CSV_CONTENT

    assert len(calls["uploads"]) == 1
    assert calls["uploads"][0]["content_type"] == "text/csv"

    result = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        restaurant.restaurant_id,
    )

    assert result is not None


def test_cloud_download_creates_local_cache(
    cloud_environment,
    fake_cloud_storage,
):
    db, restaurant = cloud_environment

    dataset = create_cloud_dataset(
        db,
        restaurant,
    )

    object_path = (
        f"{restaurant.restaurant_id}/"
        f"{dataset.stored_filename}"
    )

    file_path = dataset_storage.get_dataset_file_path(
        dataset
    )

    assert file_path.is_file()
    assert file_path.read_bytes() == CSV_CONTENT

    assert object_path in fake_cloud_storage[0]

    # A second read should use the local cache.
    second_path = dataset_storage.get_dataset_file_path(
        dataset
    )

    assert second_path == file_path

    download_calls = fake_cloud_storage[1]["downloads"]

    assert download_calls.count(object_path) == 1


def test_cloud_delete_removes_file_and_database_record(
    cloud_environment,
    fake_cloud_storage,
):
    db, restaurant = cloud_environment
    objects, calls = fake_cloud_storage

    dataset = create_cloud_dataset(
        db,
        restaurant,
    )

    object_path = (
        f"{restaurant.restaurant_id}/"
        f"{dataset.stored_filename}"
    )

    dataset_storage.get_dataset_file_path(dataset)

    dataset_storage.delete_dataset(
        db,
        dataset,
    )

    assert object_path not in objects

    assert object_path in calls["deletes"]

    result = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        restaurant.restaurant_id,
    )

    assert result is None


def test_cloud_upload_is_cleaned_when_database_commit_fails(
    cloud_environment,
    fake_cloud_storage,
    monkeypatch,
):
    db, restaurant = cloud_environment
    objects, calls = fake_cloud_storage

    def failing_commit():
        raise RuntimeError(
            "Simulated database failure."
        )

    monkeypatch.setattr(
        db,
        "commit",
        failing_commit,
    )

    with pytest.raises(RuntimeError):
        create_cloud_dataset(
            db,
            restaurant,
        )

    assert len(calls["uploads"]) == 1
    assert len(objects) == 0
    assert len(calls["deletes"]) == 1


def test_cloud_delete_restores_file_when_database_commit_fails(
    cloud_environment,
    fake_cloud_storage,
    monkeypatch,
):
    db, restaurant = cloud_environment
    objects, calls = fake_cloud_storage

    dataset = create_cloud_dataset(
        db,
        restaurant,
    )

    object_path = (
        f"{restaurant.restaurant_id}/"
        f"{dataset.stored_filename}"
    )

    def failing_commit():
        raise RuntimeError(
            "Simulated database failure."
        )

    monkeypatch.setattr(
        db,
        "commit",
        failing_commit,
    )

    with pytest.raises(RuntimeError):
        dataset_storage.delete_dataset(
            db,
            dataset,
        )

    # The original cloud file must be restored.
    assert objects[object_path] == CSV_CONTENT

    # The restore operation must use upsert.
    assert calls["uploads"][-1]["upsert"] is True

    # The database record must remain available.
    result = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        restaurant.restaurant_id,
    )

    assert result is not None


def test_cloud_storage_rejects_unsafe_dataset_path(
    cloud_environment,
    fake_cloud_storage,
):
    db, restaurant = cloud_environment
    objects, _ = fake_cloud_storage

    dataset = create_cloud_dataset(
        db,
        restaurant,
    )

    original_filename = dataset.stored_filename

    object_path = (
        f"{restaurant.restaurant_id}/"
        f"{original_filename}"
    )

    dataset.stored_filename = "../outside.csv"

    with pytest.raises(ValueError):
        dataset_storage.delete_dataset(
            db,
            dataset,
        )

    assert object_path in objects

    dataset.stored_filename = original_filename

def test_cloud_upload_preserves_file_when_refresh_fails(
    cloud_environment,
    fake_cloud_storage,
    monkeypatch,
):
    db, restaurant = cloud_environment
    objects, calls = fake_cloud_storage

    captured = {}

    def failing_refresh(instance):
        captured["dataset"] = instance
        raise RuntimeError(
            "Simulated post-commit refresh failure."
        )

    monkeypatch.setattr(
        db,
        "refresh",
        failing_refresh,
    )

    with pytest.raises(
        RuntimeError,
        match="post-commit refresh failure",
    ):
        create_cloud_dataset(
            db,
            restaurant,
        )

    dataset = captured["dataset"]

    object_path = (
        f"{restaurant.restaurant_id}/"
        f"{dataset.stored_filename}"
    )

    # The database commit succeeded, so the cloud file must remain.
    assert object_path in objects
    assert objects[object_path] == CSV_CONTENT

    # The saved database record must still be accessible.
    persisted_dataset = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        restaurant.restaurant_id,
    )

    assert persisted_dataset is not None

    # No cloud deletion should have occurred.
    assert calls["deletes"] == []