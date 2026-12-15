
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import STORAGE_DIR
from app.models.dataset import Dataset


DATASET_STORAGE_DIR = STORAGE_DIR / "datasets"


def _validate_path_component(value: str, field_name: str) -> None:
    """Reject values that could escape their intended directory."""

    if (
        not value
        or value in {".", ".."}
        or any(
            not (character.isalnum() or character in {"-", "_", "."})
            for character in value
        )
    ):
        raise ValueError(f"Invalid {field_name}.")


def _get_restaurant_directory(restaurant_id: str) -> Path:
    """Return a restaurant directory guaranteed to remain inside storage."""

    _validate_path_component(
        restaurant_id,
        "restaurant identifier",
    )

    storage_root = DATASET_STORAGE_DIR.resolve()

    restaurant_directory = (
        storage_root / restaurant_id
    ).resolve()

    try:
        restaurant_directory.relative_to(storage_root)
    except ValueError as exc:
        raise ValueError(
            "Restaurant storage path is outside the permitted directory."
        ) from exc

    return restaurant_directory


def _get_dataset_file_path(dataset: Dataset) -> Path:
    """Resolve a dataset file while preventing path traversal."""

    try:
        restaurant_directory = _get_restaurant_directory(
            dataset.restaurant_id
        )

        stored_filename = dataset.stored_filename

        _validate_path_component(
            stored_filename,
            "stored filename",
        )

        if not stored_filename.lower().endswith(".csv"):
            raise ValueError("Invalid dataset file extension.")

        file_path = (
            restaurant_directory / stored_filename
        ).resolve()

        file_path.relative_to(restaurant_directory)

        return file_path

    except (ValueError, OSError) as exc:
        raise OSError(
            "Dataset record contains an unsafe storage path."
        ) from exc


def get_dataset_file_path(dataset: Dataset) -> Path:
    """Return the safe path of an existing dataset CSV file."""

    file_path = _get_dataset_file_path(dataset)

    if not file_path.is_file():
        raise FileNotFoundError(
            "The stored dataset file does not exist."
        )

    return file_path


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

    if not isinstance(original_filename, str):
        raise ValueError("Invalid original filename.")

    if "\x00" in original_filename:
        raise ValueError("Invalid original filename.")

    normalized_filename = original_filename.replace("\\", "/")
    safe_filename = Path(normalized_filename).name

    if (
        not safe_filename
        or safe_filename in {".", ".."}
        or not safe_filename.lower().endswith(".csv")
    ):
        raise ValueError("Only CSV files are supported.")

    restaurant_directory = _get_restaurant_directory(
        restaurant_id
    )

    restaurant_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    stored_filename = f"{uuid.uuid4().hex}.csv"

    file_path = (
        restaurant_directory / stored_filename
    ).resolve()

    try:
        file_path.relative_to(restaurant_directory)
    except ValueError as exc:
        raise ValueError("Invalid dataset storage path.") from exc

    dataset = Dataset(
        restaurant_id=restaurant_id,
        original_filename=safe_filename,
        stored_filename=stored_filename,
        row_count=row_count,
        column_count=column_count,
        file_size_bytes=len(content),
    )

    file_created = False

    try:
        with file_path.open("xb") as stored_file:
            file_created = True
            stored_file.write(content)

        db.add(dataset)
        db.commit()
        db.refresh(dataset)

        return dataset

    except Exception:
        db.rollback()

        if file_created:
            try:
                file_path.unlink(missing_ok=True)
            except OSError:
                pass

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
    """Delete a dataset safely while preserving rollback capability."""

    file_path = _get_dataset_file_path(dataset)

    deletion_path = file_path.with_name(
        f".{uuid.uuid4().hex}.deleting"
    )

    file_moved = False

    try:
        if file_path.exists() or file_path.is_symlink():
            file_path.replace(deletion_path)
            file_moved = True

        db.delete(dataset)
        db.commit()

    except Exception:
        db.rollback()

        if file_moved:
            try:
                deletion_path.replace(file_path)
            except OSError as restore_error:
                raise OSError(
                    "Database deletion failed and the original file "
                    "could not be restored."
                ) from restore_error

        raise

    if file_moved:
        deletion_path.unlink()
