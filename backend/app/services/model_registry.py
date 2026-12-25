import logging
import io
import json
import math
import os
import re

from datetime import datetime, timezone
from pathlib import Path

import joblib

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import (
    MODEL_STORAGE_DIR,
    STORAGE_BACKEND,
)

from app.models.model_version import ModelVersion
from app.models.restaurant import Restaurant

from app.services.cloud_storage import (
    upload_storage_object,
    download_storage_object,
    delete_storage_object,
)


logger = logging.getLogger(__name__)

RESTAURANT_ID_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"
)


# --------------------------------------------------
# VALIDATION
# --------------------------------------------------

def _validate_restaurant_id(restaurant_id: str) -> None:
    """Validate a restaurant identifier."""

    if not isinstance(restaurant_id, str):
        raise ValueError("Restaurant ID must be a string.")

    if not RESTAURANT_ID_PATTERN.fullmatch(restaurant_id):
        raise ValueError(
            "Invalid restaurant ID. Use letters, numbers, "
            "hyphens, or underscores only."
        )


def _get_restaurant_directory(
    restaurant_id: str,
) -> Path:
    """Return a safe local storage directory."""

    _validate_restaurant_id(restaurant_id)

    return MODEL_STORAGE_DIR / restaurant_id


def _get_cloud_artifact_path(
    restaurant_id: str,
    artifact_name: str,
) -> str:
    """Build a safe restaurant-specific cloud artifact path."""

    _validate_restaurant_id(restaurant_id)

    if (
        not isinstance(artifact_name, str)
        or Path(artifact_name).name != artifact_name
        or not artifact_name.endswith(".joblib")
    ):
        raise ValueError("Invalid model artifact filename.")

    return f"models/{restaurant_id}/{artifact_name}"


def _get_metadata_path(
    restaurant_id: str,
) -> Path:
    """Return the local JSON metadata path."""

    return (
        _get_restaurant_directory(restaurant_id)
        / "metadata.json"
    )


def _validate_metrics(metrics: dict) -> dict:
    """Validate and normalize model evaluation metrics."""

    if not isinstance(metrics, dict) or not metrics:
        raise ValueError(
            "Model metrics must be a non-empty dictionary."
        )

    validated_metrics = {}

    for name, value in metrics.items():

        if not isinstance(name, str) or not name:
            raise ValueError(
                "Metric names must be non-empty strings."
            )

        if value is None:
            validated_metrics[name] = None
            continue

        if isinstance(value, bool) or not isinstance(
            value,
            (int, float),
        ):
            raise ValueError(
                f"Metric '{name}' must be a number or None."
            )

        if not math.isfinite(float(value)):
            raise ValueError(
                f"Metric '{name}' must be finite."
            )

        validated_metrics[name] = float(value)

    return validated_metrics


def _validate_training_parameters(
    model_name: str,
    historical_days: int,
    training_samples: int,
) -> None:
    """Validate model training metadata."""

    if not isinstance(model_name, str) or not model_name.strip():
        raise ValueError("Model name cannot be empty.")

    if (
        isinstance(historical_days, bool)
        or not isinstance(historical_days, int)
        or historical_days <= 0
    ):
        raise ValueError(
            "Historical days must be a positive integer."
        )

    if (
        isinstance(training_samples, bool)
        or not isinstance(training_samples, int)
        or training_samples <= 0
    ):
        raise ValueError(
            "Training samples must be a positive integer."
        )


# --------------------------------------------------
# LOCAL REGISTRY
# --------------------------------------------------

def _read_metadata(restaurant_id: str) -> dict:
    """Read local JSON model registry metadata."""

    metadata_path = _get_metadata_path(restaurant_id)

    if not metadata_path.exists():
        return {
            "restaurant_id": restaurant_id,
            "latest_version": 0,
            "versions": [],
        }

    try:
        metadata = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(
            f"Unable to read model metadata: {exc}"
        ) from exc

    if (
        not isinstance(metadata, dict)
        or metadata.get("restaurant_id") != restaurant_id
        or not isinstance(metadata.get("versions"), list)
    ):
        raise RuntimeError(
            "Model registry metadata is invalid."
        )

    return metadata


def _write_metadata_atomically(
    restaurant_id: str,
    metadata: dict,
) -> None:
    """Write local JSON metadata atomically."""

    directory = _get_restaurant_directory(restaurant_id)

    metadata_path = _get_metadata_path(restaurant_id)

    temporary_path = directory / "metadata.tmp"

    try:
        temporary_path.write_text(
            json.dumps(
                metadata,
                indent=4,
                allow_nan=False,
            ),
            encoding="utf-8",
        )

        os.replace(
            temporary_path,
            metadata_path,
        )

    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def _save_local_model(
    restaurant_id: str,
    model,
    model_name: str,
    metrics: dict,
    historical_days: int,
    training_samples: int,
) -> dict:
    """Save a model using the existing local JSON registry."""

    restaurant_directory = _get_restaurant_directory(
        restaurant_id
    )

    restaurant_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    registry = _read_metadata(restaurant_id)

    version = registry["latest_version"] + 1

    artifact_name = f"model_v{version}.joblib"

    artifact_path = restaurant_directory / artifact_name

    temporary_artifact_path = (
        restaurant_directory / f"{artifact_name}.tmp"
    )

    try:
        joblib.dump(
            model,
            temporary_artifact_path,
        )

        os.replace(
            temporary_artifact_path,
            artifact_path,
        )

    finally:
        if temporary_artifact_path.exists():
            temporary_artifact_path.unlink()

    version_metadata = {
        "version": version,
        "model_name": model_name.strip(),
        "artifact": artifact_name,
        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "historical_days": historical_days,
        "training_samples": training_samples,
        "metrics": metrics,
    }

    registry["latest_version"] = version

    registry["versions"].append(version_metadata)

    try:
        _write_metadata_atomically(
            restaurant_id,
            registry,
        )

    except Exception:
        if artifact_path.exists():
            artifact_path.unlink()

        raise

    return version_metadata.copy()


def _load_local_model(
    restaurant_id: str,
    version: int | None = None,
) -> dict:
    """Load a model from local storage."""

    registry = _read_metadata(restaurant_id)

    if not registry["versions"]:
        raise FileNotFoundError(
            f"No trained model found for restaurant '{restaurant_id}'."
        )

    if version is None:
        version = registry["latest_version"]

    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version <= 0
    ):
        raise ValueError(
            "Model version must be a positive integer."
        )

    version_metadata = next(
        (
            item
            for item in registry["versions"]
            if item.get("version") == version
        ),
        None,
    )

    if version_metadata is None:
        raise FileNotFoundError(
            f"Model version {version} does not exist "
            f"for restaurant '{restaurant_id}'."
        )

    artifact_name = version_metadata.get("artifact")

    if (
        not isinstance(artifact_name, str)
        or Path(artifact_name).name != artifact_name
        or not artifact_name.endswith(".joblib")
    ):
        raise RuntimeError(
            "Model artifact metadata is invalid."
        )

    artifact_path = (
        _get_restaurant_directory(restaurant_id)
        / artifact_name
    )

    if not artifact_path.is_file():
        raise FileNotFoundError(
            f"Model artifact not found: {artifact_path}"
        )

    try:
        model = joblib.load(artifact_path)

    except Exception as exc:
        raise RuntimeError(
            f"Unable to load model artifact: {exc}"
        ) from exc

    return {
        "model": model,
        "metadata": version_metadata.copy(),
    }


# --------------------------------------------------
# CLOUD REGISTRY
# --------------------------------------------------

def _cloud_metadata_to_dict(
    record: ModelVersion,
) -> dict:
    """Convert a PostgreSQL model record into API metadata."""

    created_at = record.created_at

    if created_at.tzinfo is None:
        created_at = created_at.replace(
            tzinfo=timezone.utc
        )

    return {
        "version": record.version,
        "model_name": record.model_name,
        "artifact": record.artifact,
        "created_at": created_at.isoformat(),
        "historical_days": record.historical_days,
        "training_samples": record.training_samples,
        "metrics": dict(record.metrics),
    }


def _require_cloud_database(
    db: Session | None,
) -> Session:
    """Require a database session for cloud registry operations."""

    if db is None:
        raise RuntimeError(
            "A database session is required for the cloud model registry."
        )

    return db


def _save_cloud_model(
    restaurant_id: str,
    model,
    model_name: str,
    metrics: dict,
    historical_days: int,
    training_samples: int,
    db: Session,
) -> dict:
    """Save a model to Supabase Storage and metadata to PostgreSQL."""

    uploaded_object_path = None
    version = None
    record = None

    try:
        # Lock the restaurant row to serialize model version allocation.
        restaurant = db.scalar(
            select(Restaurant)
            .where(
                Restaurant.restaurant_id == restaurant_id
            )
            .with_for_update()
        )

        if restaurant is None:
            raise ValueError("Restaurant does not exist.")

        latest_version = db.scalar(
            select(func.max(ModelVersion.version)).where(
                ModelVersion.restaurant_id == restaurant_id
            )
        ) or 0

        version = latest_version + 1
        artifact_name = f"model_v{version}.joblib"

        object_path = _get_cloud_artifact_path(
            restaurant_id,
            artifact_name,
        )

        model_buffer = io.BytesIO()

        joblib.dump(model, model_buffer)

        model_content = model_buffer.getvalue()

        # Track the path before upload so a partial upload can be cleaned.
        uploaded_object_path = object_path

        upload_storage_object(
            object_path=object_path,
            content=model_content,
            content_type="application/octet-stream",
        )

        record = ModelVersion(
            restaurant_id=restaurant_id,
            version=version,
            model_name=model_name.strip(),
            artifact=artifact_name,
            created_at=datetime.now(timezone.utc),
            historical_days=historical_days,
            training_samples=training_samples,
            metrics=metrics,
        )

        db.add(record)
        db.commit()

    except Exception:
        try:
            db.rollback()
        except Exception:
            logger.exception(
                "Database rollback failed after cloud model save."
            )

        # Verify whether the model metadata was committed.
        record_exists = None

        if uploaded_object_path is not None and version is not None:
            try:
                persisted_record = db.scalar(
                    select(ModelVersion).where(
                        ModelVersion.restaurant_id == restaurant_id,
                        ModelVersion.version == version,
                        ModelVersion.artifact == f"model_v{version}.joblib",
                    )
                )

                record_exists = persisted_record is not None

            except Exception:
                logger.exception(
                    "Could not verify cloud model persistence. "
                    "Preserving its artifact."
                )

        if uploaded_object_path is not None:
            if record_exists is False:
                try:
                    delete_storage_object(uploaded_object_path)
                except Exception:
                    logger.exception(
                        "Could not clean up an uncommitted model artifact: %s",
                        uploaded_object_path,
                    )

            elif record_exists is True:
                logger.warning(
                    "Model metadata exists after a commit error. "
                    "Preserving artifact: %s",
                    uploaded_object_path,
                )

            else:
                logger.warning(
                    "Model persistence is uncertain. "
                    "Preserving artifact: %s",
                    uploaded_object_path,
                )

        raise

    # No refresh is needed: all metadata fields were assigned before commit.
    # Avoid another database operation after a successful commit.
    return _cloud_metadata_to_dict(record)

def _load_cloud_model(
    restaurant_id: str,
    version: int | None,
    db: Session,
) -> dict:
    """Load model metadata from PostgreSQL and its artifact from Supabase."""

    _validate_restaurant_id(restaurant_id)

    if version is not None and (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version <= 0
    ):
        raise ValueError(
            "Model version must be a positive integer."
        )

    statement = select(ModelVersion).where(
        ModelVersion.restaurant_id == restaurant_id
    )

    if version is not None:
        statement = statement.where(
            ModelVersion.version == version
        )

    record = db.scalar(
        statement.order_by(
            ModelVersion.version.desc()
        )
    )

    if record is None:
        if version is None:
            raise FileNotFoundError(
                f"No trained model found for restaurant '{restaurant_id}'."
            )

        raise FileNotFoundError(
            f"Model version {version} does not exist "
            f"for restaurant '{restaurant_id}'."
        )

    object_path = _get_cloud_artifact_path(
        restaurant_id,
        record.artifact,
    )

    content = download_storage_object(
        object_path
    )

    try:
        model = joblib.load(
            io.BytesIO(content)
        )

    except Exception as exc:
        raise RuntimeError(
            f"Unable to load cloud model artifact: {exc}"
        ) from exc

    return {
        "model": model,
        "metadata": _cloud_metadata_to_dict(record),
    }


def _list_cloud_model_versions(
    restaurant_id: str,
    db: Session,
) -> list[dict]:
    """List model versions from PostgreSQL."""

    _validate_restaurant_id(restaurant_id)

    statement = (
        select(ModelVersion)
        .where(
            ModelVersion.restaurant_id == restaurant_id
        )
        .order_by(ModelVersion.version.asc())
    )

    records = db.scalars(statement).all()

    return [
        _cloud_metadata_to_dict(record)
        for record in records
    ]


def _get_latest_cloud_model_metadata(
    restaurant_id: str,
    db: Session,
) -> dict | None:
    """Get the latest model metadata from PostgreSQL."""

    _validate_restaurant_id(restaurant_id)

    statement = (
        select(ModelVersion)
        .where(
            ModelVersion.restaurant_id == restaurant_id
        )
        .order_by(ModelVersion.version.desc())
    )

    record = db.scalar(statement)

    if record is None:
        return None

    return _cloud_metadata_to_dict(record)


# --------------------------------------------------
# PUBLIC MODEL REGISTRY FUNCTIONS
# --------------------------------------------------

def save_model_for_restaurant(
    restaurant_id: str,
    model,
    model_name: str,
    metrics: dict,
    historical_days: int,
    training_samples: int,
    db: Session | None = None,
) -> dict:
    """
    Save a new restaurant-specific model version.

    Local mode:
        Save the artifact and JSON metadata locally.

    Supabase mode:
        Save the artifact in Supabase Storage and metadata
        in PostgreSQL.
    """

    _validate_restaurant_id(restaurant_id)

    _validate_training_parameters(
        model_name,
        historical_days,
        training_samples,
    )

    validated_metrics = _validate_metrics(metrics)

    if STORAGE_BACKEND == "local":
        return _save_local_model(
            restaurant_id=restaurant_id,
            model=model,
            model_name=model_name,
            metrics=validated_metrics,
            historical_days=historical_days,
            training_samples=training_samples,
        )

    if STORAGE_BACKEND == "supabase":
        return _save_cloud_model(
            restaurant_id=restaurant_id,
            model=model,
            model_name=model_name,
            metrics=validated_metrics,
            historical_days=historical_days,
            training_samples=training_samples,
            db=_require_cloud_database(db),
        )

    raise RuntimeError("Unsupported model storage backend.")


def load_model_for_restaurant(
    restaurant_id: str,
    version: int | None = None,
    db: Session | None = None,
) -> dict:
    """
    Load a specific model version or the latest version.

    Only load trusted model artifacts. Joblib deserialization
    can execute code from an untrusted file.
    """

    if STORAGE_BACKEND == "local":
        return _load_local_model(
            restaurant_id,
            version,
        )

    if STORAGE_BACKEND == "supabase":
        return _load_cloud_model(
            restaurant_id,
            version,
            db=_require_cloud_database(db),
        )

    raise RuntimeError("Unsupported model storage backend.")


def list_model_versions(
    restaurant_id: str,
    db: Session | None = None,
) -> list[dict]:
    """Return all model versions for a restaurant."""

    if STORAGE_BACKEND == "local":

        registry = _read_metadata(restaurant_id)

        return [
            item.copy()
            for item in registry["versions"]
        ]

    if STORAGE_BACKEND == "supabase":
        return _list_cloud_model_versions(
            restaurant_id,
            db=_require_cloud_database(db),
        )

    raise RuntimeError("Unsupported model storage backend.")


def get_latest_model_metadata(
    restaurant_id: str,
    db: Session | None = None,
) -> dict | None:
    """Return metadata for the latest model version."""

    if STORAGE_BACKEND == "local":

        registry = _read_metadata(restaurant_id)

        if not registry["versions"]:
            return None

        return next(
            (
                item.copy()
                for item in registry["versions"]
                if item.get("version") == registry["latest_version"]
            ),
            None,
        )

    if STORAGE_BACKEND == "supabase":
        return _get_latest_cloud_model_metadata(
            restaurant_id,
            db=_require_cloud_database(db),
        )

    raise RuntimeError("Unsupported model storage backend.")
