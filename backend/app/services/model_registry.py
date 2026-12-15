
import json
import math
import os
import re

from datetime import datetime, timezone
from pathlib import Path

import joblib

from app.core.config import MODEL_STORAGE_DIR


RESTAURANT_ID_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$"
)


def _get_restaurant_directory(restaurant_id: str) -> Path:
    """Return a safe storage directory for a restaurant."""

    if not isinstance(restaurant_id, str):
        raise ValueError("Restaurant ID must be a string.")

    if not RESTAURANT_ID_PATTERN.fullmatch(restaurant_id):
        raise ValueError(
            "Invalid restaurant ID. Use letters, numbers, "
            "hyphens, or underscores only."
        )

    return MODEL_STORAGE_DIR / restaurant_id


def _get_metadata_path(restaurant_id: str) -> Path:
    """Return the metadata JSON path."""

    return (
        _get_restaurant_directory(restaurant_id)
        / "metadata.json"
    )


def _read_metadata(restaurant_id: str) -> dict:
    """Read model registry metadata."""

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
        raise RuntimeError("Model registry metadata is invalid.")

    return metadata


def _validate_metrics(metrics: dict) -> dict:
    """Validate and normalize model evaluation metrics."""

    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("Model metrics must be a non-empty dictionary.")

    validated_metrics = {}

    for name, value in metrics.items():

        if not isinstance(name, str) or not name:
            raise ValueError("Metric names must be non-empty strings.")

        if value is None:
            validated_metrics[name] = None
            continue

        if isinstance(value, bool) or not isinstance(
            value, (int, float)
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


def _write_metadata_atomically(
    restaurant_id: str,
    metadata: dict,
) -> None:
    """Write metadata safely using a temporary file."""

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


def save_model_for_restaurant(
    restaurant_id: str,
    model,
    model_name: str,
    metrics: dict,
    historical_days: int,
    training_samples: int,
) -> dict:
    """
    Save a trained model as a new restaurant-specific version.

    Returns:
        Metadata describing the newly saved model.
    """

    if not isinstance(model_name, str) or not model_name.strip():
        raise ValueError("Model name cannot be empty.")

    if (
        isinstance(historical_days, bool)
        or not isinstance(historical_days, int)
        or historical_days <= 0
    ):
        raise ValueError("Historical days must be a positive integer.")

    if (
        isinstance(training_samples, bool)
        or not isinstance(training_samples, int)
        or training_samples <= 0
    ):
        raise ValueError("Training samples must be a positive integer.")

    validated_metrics = _validate_metrics(metrics)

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
        # Write the model to a temporary artifact first.
        joblib.dump(
            model,
            temporary_artifact_path,
        )

        # Move the completed artifact to its final location.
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
        "metrics": validated_metrics,
    }

    registry["latest_version"] = version
    registry["versions"].append(version_metadata)

    try:
        _write_metadata_atomically(
            restaurant_id,
            registry,
        )

    except Exception:
        # Do not leave an unregistered model artifact.
        if artifact_path.exists():
            artifact_path.unlink()
        raise

    return version_metadata.copy()


def load_model_for_restaurant(
    restaurant_id: str,
    version: int | None = None,
) -> dict:
    """
    Load a specific model version or the latest version.

    Returns:
        Dictionary containing the loaded model and its metadata.

    Note:
        Load only trusted model files. Joblib loading uses Python
        object deserialization and must not load untrusted artifacts.
    """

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
        raise ValueError("Model version must be a positive integer.")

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
        raise RuntimeError("Model artifact metadata is invalid.")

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


def list_model_versions(restaurant_id: str) -> list[dict]:
    """Return all registered model versions for a restaurant."""

    registry = _read_metadata(restaurant_id)

    return [
        item.copy()
        for item in registry["versions"]
    ]


def get_latest_model_metadata(
    restaurant_id: str,
) -> dict | None:
    """Return metadata for the latest model version."""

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
