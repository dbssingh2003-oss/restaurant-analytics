import logging
import os
import uuid

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import (
    STORAGE_DIR,
    STORAGE_BACKEND,
)

from app.models.dataset import Dataset

from app.services.cloud_storage import (
    upload_storage_object,
    download_storage_object,
    delete_storage_object,
)


logger = logging.getLogger(__name__)

DATASET_STORAGE_DIR = STORAGE_DIR / "datasets"

REMOTE_CACHE_DIR = (
    STORAGE_DIR / "remote_cache" / "datasets"
)


def _validate_path_component(
    value: str,
    field_name: str,
) -> None:
    """Reject unsafe path components."""

    if (
        not value
        or value in {".", ".."}
        or any(
            not (
                character.isalnum()
                or character in {"-", "_", "."}
            )
            for character in value
        )
    ):
        raise ValueError(f"Invalid {field_name}.")


def _get_restaurant_directory(
    restaurant_id: str,
) -> Path:
    """Return a safe local restaurant directory."""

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


def _get_dataset_file_path(
    dataset: Dataset,
) -> Path:
    """Resolve a safe local CSV path."""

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


def _get_remote_object_path(
    dataset: Dataset,
) -> str:
    """Construct the restaurant-specific cloud object path."""

    _validate_path_component(
        dataset.restaurant_id,
        "restaurant identifier",
    )

    _validate_path_component(
        dataset.stored_filename,
        "stored filename",
    )

    if not dataset.stored_filename.lower().endswith(".csv"):
        raise ValueError("Invalid dataset file extension.")

    return (
        f"{dataset.restaurant_id}/"
        f"{dataset.stored_filename}"
    )


def _get_remote_cache_path(
    dataset: Dataset,
) -> Path:
    """Return a safe local cache path for a cloud dataset."""

    _validate_path_component(
        dataset.restaurant_id,
        "restaurant identifier",
    )

    _validate_path_component(
        dataset.stored_filename,
        "stored filename",
    )

    cache_root = REMOTE_CACHE_DIR.resolve()

    restaurant_directory = (
        cache_root / dataset.restaurant_id
    ).resolve()

    try:
        restaurant_directory.relative_to(cache_root)

    except ValueError as exc:
        raise ValueError(
            "Remote cache path is outside the permitted directory."
        ) from exc

    cache_path = (
        restaurant_directory / dataset.stored_filename
    ).resolve()

    try:
        cache_path.relative_to(restaurant_directory)

    except ValueError as exc:
        raise ValueError("Invalid remote cache path.") from exc

    return cache_path


def get_dataset_file_path(
    dataset: Dataset,
) -> Path:
    """
    Return an existing dataset CSV file.

    Local mode:
        Use the normal filesystem.

    Supabase mode:
        Download the private cloud object into a temporary
        local cache and return its path.
    """

    if STORAGE_BACKEND == "local":

        file_path = _get_dataset_file_path(dataset)

        if not file_path.is_file():
            raise FileNotFoundError(
                "The stored dataset file does not exist."
            )

        return file_path

    if STORAGE_BACKEND != "supabase":
        raise RuntimeError("Unsupported storage backend.")

    cache_path = _get_remote_cache_path(dataset)

    if cache_path.is_file():
        return cache_path

    object_path = _get_remote_object_path(dataset)

    content = download_storage_object(object_path)

    cache_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = cache_path.with_name(
        f".{uuid.uuid4().hex}.tmp"
    )

    try:
        with temporary_path.open("xb") as stored_file:
            stored_file.write(content)

        os.replace(
            temporary_path,
            cache_path,
        )

    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return cache_path


def save_dataset(
    db: Session,
    restaurant_id: str,
    original_filename: str,
    content: bytes,
    row_count: int,
    column_count: int,
) -> Dataset:
    """Save a CSV and create its restaurant-specific database record."""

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

    _validate_path_component(
        restaurant_id,
        "restaurant identifier",
    )

    stored_filename = f"{uuid.uuid4().hex}.csv"

    dataset = Dataset(
        restaurant_id=restaurant_id,
        original_filename=safe_filename,
        stored_filename=stored_filename,
        row_count=row_count,
        column_count=column_count,
        file_size_bytes=len(content),
    )

    file_created = False
    local_file_path = None
    remote_object_path = None

    try:
        if STORAGE_BACKEND == "local":
            restaurant_directory = _get_restaurant_directory(
                restaurant_id
            )

            restaurant_directory.mkdir(
                parents=True,
                exist_ok=True,
            )

            local_file_path = (
                restaurant_directory / stored_filename
            ).resolve()

            try:
                local_file_path.relative_to(restaurant_directory)
            except ValueError as exc:
                raise ValueError(
                    "Invalid dataset storage path."
                ) from exc

            with local_file_path.open("xb") as stored_file:
                file_created = True
                stored_file.write(content)

        elif STORAGE_BACKEND == "supabase":
            remote_object_path = (
                f"{restaurant_id}/{stored_filename}"
            )

            # Mark the object for cleanup before upload.
            # This also covers an upload that partially succeeds.
            file_created = True

            upload_storage_object(
                object_path=remote_object_path,
                content=content,
                content_type="text/csv",
            )

        else:
            raise RuntimeError("Unsupported storage backend.")

    except Exception:
        # File creation/upload failed before database insertion.
        if file_created:
            if STORAGE_BACKEND == "local" and local_file_path:
                try:
                    local_file_path.unlink(missing_ok=True)
                except Exception:
                    logger.exception(
                        "Could not clean up a failed local dataset upload."
                    )

            elif STORAGE_BACKEND == "supabase" and remote_object_path:
                try:
                    delete_storage_object(remote_object_path)
                except Exception:
                    logger.exception(
                        "Could not clean up a failed cloud dataset upload."
                    )

        raise

    # Commit separately from the post-commit refresh.
    try:
        db.add(dataset)
        db.commit()

    except Exception:
        try:
            db.rollback()
        except Exception:
            logger.exception(
                "Database rollback failed after dataset save."
            )

        # A failed commit can have an uncertain outcome.
        # Verify whether the database record actually exists.
        record_exists = None

        try:
            persisted_dataset = db.scalar(
                select(Dataset).where(
                    Dataset.dataset_id == dataset.dataset_id,
                    Dataset.restaurant_id == restaurant_id,
                    Dataset.stored_filename == stored_filename,
                )
            )

            record_exists = persisted_dataset is not None

        except Exception:
            logger.exception(
                "Could not verify dataset persistence. "
                "Preserving the uploaded file."
            )

        if record_exists is False and file_created:
            if STORAGE_BACKEND == "local" and local_file_path:
                try:
                    local_file_path.unlink(missing_ok=True)
                except Exception:
                    logger.exception(
                        "Could not remove an uncommitted local dataset."
                    )

            elif STORAGE_BACKEND == "supabase" and remote_object_path:
                try:
                    delete_storage_object(remote_object_path)
                except Exception:
                    logger.exception(
                        "Could not remove an uncommitted cloud dataset."
                    )

        elif record_exists is True:
            logger.warning(
                "Dataset record exists after a commit error. "
                "Preserving its file: %s",
                dataset.dataset_id,
            )

        else:
            logger.warning(
                "Dataset persistence is uncertain. "
                "Preserving its file: %s",
                dataset.dataset_id,
            )

        raise

    # A refresh failure must never delete a committed dataset file.
    try:
        db.refresh(dataset)
    except Exception:
        logger.exception(
            "Dataset was committed but refresh failed. "
            "Preserving its file: %s",
            dataset.dataset_id,
        )
        raise

    return dataset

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
    """Retrieve a dataset owned by the authenticated restaurant."""

    statement = select(Dataset).where(
        Dataset.dataset_id == dataset_id,
        Dataset.restaurant_id == restaurant_id,
    )

    return db.scalar(statement)


def delete_dataset(
    db: Session,
    dataset: Dataset,
) -> None:
    """Delete a dataset while attempting to preserve rollback safety."""

    if STORAGE_BACKEND == "local":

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

        return

    if STORAGE_BACKEND == "supabase":

        object_path = _get_remote_object_path(dataset)

        # Preserve the original file so it can be restored
        # if the database transaction fails.
        original_content = download_storage_object(
            object_path
        )

        delete_storage_object(object_path)

        try:
            db.delete(dataset)
            db.commit()

        except Exception:
            db.rollback()

            try:
                upload_storage_object(
                    object_path=object_path,
                    content=original_content,
                    content_type="text/csv",
                    upsert=True,
                )

            except OSError as restore_error:
                raise OSError(
                    "Database deletion failed and the cloud file "
                    "could not be restored."
                ) from restore_error

            raise

        # The database and cloud deletion succeeded.
        # Remove any previously downloaded local cache.
        try:
            cache_path = _get_remote_cache_path(dataset)
            cache_path.unlink(missing_ok=True)

        except (OSError, ValueError):
            pass

        return

    raise RuntimeError("Unsupported storage backend.")
