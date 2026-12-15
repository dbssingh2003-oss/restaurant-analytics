
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.restaurant import Restaurant
from app.services import dataset_storage


@pytest.fixture
def db_session(tmp_path, monkeypatch):
    """Create an isolated database and file storage directory."""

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

    db = TestingSessionLocal()

    restaurant = Restaurant(
        restaurant_name="Test Restaurant",
        owner_email="storage.test@example.com",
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


def test_save_dataset(db_session):
    db, restaurant = db_session

    content = (
        b"order_id,order_date,quantity,unit_price\n"
        b"101,2026-01-01,2,150\n"
    )

    dataset = dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename="sales.csv",
        content=content,
        row_count=1,
        column_count=4,
    )

    assert dataset.dataset_id is not None
    assert dataset.original_filename == "sales.csv"
    assert dataset.row_count == 1
    assert dataset.column_count == 4
    assert dataset.file_size_bytes == len(content)

    file_path = (
        dataset_storage.DATASET_STORAGE_DIR
        / restaurant.restaurant_id
        / dataset.stored_filename
    )

    assert file_path.exists()
    assert file_path.read_bytes() == content


def test_list_datasets_is_restaurant_specific(db_session):
    db, restaurant = db_session

    dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename="sales.csv",
        content=b"sample csv data",
        row_count=1,
        column_count=4,
    )

    results = dataset_storage.list_datasets(
        db,
        restaurant.restaurant_id,
    )

    assert len(results) == 1
    assert results[0].restaurant_id == restaurant.restaurant_id


def test_get_dataset_only_returns_owner_dataset(db_session):
    db, restaurant = db_session

    dataset = dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename="sales.csv",
        content=b"sample csv data",
        row_count=1,
        column_count=4,
    )

    result = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        restaurant.restaurant_id,
    )

    assert result is not None
    assert result.dataset_id == dataset.dataset_id

    unauthorized_result = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        "another_restaurant",
    )

    assert unauthorized_result is None


def test_delete_dataset(db_session):
    db, restaurant = db_session

    dataset = dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename="sales.csv",
        content=b"sample csv data",
        row_count=1,
        column_count=4,
    )

    file_path = (
        dataset_storage.DATASET_STORAGE_DIR
        / restaurant.restaurant_id
        / dataset.stored_filename
    )

    assert file_path.exists()

    dataset_storage.delete_dataset(db, dataset)

    assert not file_path.exists()

    result = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        restaurant.restaurant_id,
    )

    assert result is None


def test_save_dataset_rejects_empty_content(db_session):
    db, restaurant = db_session

    with pytest.raises(ValueError):
        dataset_storage.save_dataset(
            db=db,
            restaurant_id=restaurant.restaurant_id,
            original_filename="sales.csv",
            content=b"",
            row_count=0,
            column_count=4,
        )


def test_save_dataset_rejects_non_csv(db_session):
    db, restaurant = db_session

    with pytest.raises(ValueError):
        dataset_storage.save_dataset(
            db=db,
            restaurant_id=restaurant.restaurant_id,
            original_filename="sales.txt",
            content=b"sample data",
            row_count=1,
            column_count=1,
        )


def test_save_dataset_sanitizes_windows_filename(db_session):
    db, restaurant = db_session

    dataset = dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename=r"C:\private\sales.csv",
        content=b"sample csv data",
        row_count=1,
        column_count=4,
    )

    assert dataset.original_filename == "sales.csv"


def test_save_dataset_rejects_unsafe_restaurant_id(db_session):
    db, restaurant = db_session

    with pytest.raises(ValueError):
        dataset_storage.save_dataset(
            db=db,
            restaurant_id="../outside",
            original_filename="sales.csv",
            content=b"sample csv data",
            row_count=1,
            column_count=4,
        )


def test_save_dataset_removes_file_when_database_commit_fails(
    db_session,
    monkeypatch,
):
    db, restaurant = db_session

    def failing_commit():
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(db, "commit", failing_commit)

    with pytest.raises(RuntimeError):
        dataset_storage.save_dataset(
            db=db,
            restaurant_id=restaurant.restaurant_id,
            original_filename="sales.csv",
            content=b"sample csv data",
            row_count=1,
            column_count=4,
        )

    restaurant_directory = (
        dataset_storage.DATASET_STORAGE_DIR
        / restaurant.restaurant_id
    )

    assert list(restaurant_directory.iterdir()) == []


def test_delete_restores_file_when_database_commit_fails(
    db_session,
    monkeypatch,
):
    db, restaurant = db_session

    dataset = dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename="sales.csv",
        content=b"sample csv data",
        row_count=1,
        column_count=4,
    )

    file_path = (
        dataset_storage.DATASET_STORAGE_DIR
        / restaurant.restaurant_id
        / dataset.stored_filename
    )

    def failing_commit():
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(db, "commit", failing_commit)

    with pytest.raises(RuntimeError):
        dataset_storage.delete_dataset(db, dataset)

    assert file_path.exists()
    assert file_path.read_bytes() == b"sample csv data"

    result = dataset_storage.get_dataset(
        db,
        dataset.dataset_id,
        restaurant.restaurant_id,
    )

    assert result is not None


def test_delete_rejects_unsafe_stored_filename(db_session):
    db, restaurant = db_session

    dataset = dataset_storage.save_dataset(
        db=db,
        restaurant_id=restaurant.restaurant_id,
        original_filename="sales.csv",
        content=b"sample csv data",
        row_count=1,
        column_count=4,
    )

    original_filename = dataset.stored_filename

    dataset.stored_filename = "../outside.csv"

    with pytest.raises(OSError):
        dataset_storage.delete_dataset(db, dataset)

    dataset.stored_filename = original_filename

    file_path = (
        dataset_storage.DATASET_STORAGE_DIR
        / restaurant.restaurant_id
        / original_filename
    )

    assert file_path.exists()
