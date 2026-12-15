
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import STORAGE_DIR
from app.models.dataset import Dataset


DATASET_STORAGE_DIR = STORAGE_DIR / "datasets"


def save_dataset(
    db: Session,
    restaurant_id: str,
    original_filename: str,
    content: bytes,
    row_count: int,
    column_count: int,
) -> Dataset:
    """Save a restaurant's CSV file and create its database record."""

    if not content:
        raise ValueError("Cannot save an empty file.")

    safe_filename = Path(original_filename).name

    if not safe_filename.lower().endswith(".csv"):
        raise ValueError("Only CSV files are supported.")

    restaurant_directory = DATASET_STORAGE_DIR / restaurant_id
    restaurant_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    stored_filename = f"{uuid.uuid4().hex}.csv"
    file_path = restaurant_directory / stored_filename

    dataset = Dataset(
        restaurant_id=restaurant_id,
        original_filename=safe_filename,
        stored_filename=stored_filename,
        row_count=row_count,
        column_count=column_count,
        file_size_bytes=len(content),
    )

    try:
        file_path.write_bytes(content)

        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        return dataset

    except Exception:
        db.rollback()

        if file_path.exists():
            file_path.unlink()

        raise


def list_datasets(
    db: Session,
    restaurant_id: str,
) -> list[Dataset]:
    """Return datasets belonging only to the given restaurant."""

    statement = (
        select(Dataset)
        .where(Dataset.restaurant_id == restaurant_id)
        .order_by(Dataset.created_at.desc())
    )

    return list(db.scalars(statement).all())


def get_dataset(
    db: Session,
    dataset_id: str,
    restaurant_id: str,
) -> Dataset | None:
    """Find a dataset belonging to the authenticated restaurant."""

    statement = select(Dataset).where(
        Dataset.dataset_id == dataset_id,
        Dataset.restaurant_id == restaurant_id,
    )

    return db.scalar(statement)


def delete_dataset(
    db: Session,
    dataset: Dataset,
) -> None:
    """Delete a dataset record and its stored CSV file."""

    restaurant_directory = (
        DATASET_STORAGE_DIR / dataset.restaurant_id
    )

    file_path = restaurant_directory / dataset.stored_filename

    try:
        db.delete(dataset)
        db.commit()

    except Exception:
        db.rollback()
        raise

    if file_path.exists():
        file_path.unlink()
