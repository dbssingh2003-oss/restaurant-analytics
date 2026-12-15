
import numpy as np
import pytest

from sklearn.linear_model import LinearRegression

from app.services import model_registry


@pytest.fixture
def isolated_storage(tmp_path, monkeypatch):
    """Use a temporary model directory for each test."""

    monkeypatch.setattr(
        model_registry,
        "MODEL_STORAGE_DIR",
        tmp_path,
    )

    return tmp_path


def create_model(offset=0):
    """Create a small fitted regression model for testing."""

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


def sample_metrics():
    return {
        "mae": 125.5,
        "rmse": 150.25,
        "r2": 0.85,
    }


def save_sample_model(
    restaurant_id="restaurant_001",
    offset=0,
):
    return model_registry.save_model_for_restaurant(
        restaurant_id=restaurant_id,
        model=create_model(offset),
        model_name="linear_regression",
        metrics=sample_metrics(),
        historical_days=90,
        training_samples=83,
    )


def test_save_model_creates_first_version(isolated_storage):
    result = save_sample_model()

    assert result["version"] == 1
    assert result["model_name"] == "linear_regression"
    assert result["historical_days"] == 90
    assert result["training_samples"] == 83

    restaurant_directory = (
        isolated_storage / "restaurant_001"
    )

    assert (restaurant_directory / "model_v1.joblib").exists()
    assert (restaurant_directory / "metadata.json").exists()


def test_save_model_increments_versions(isolated_storage):
    first = save_sample_model()

    second = save_sample_model(offset=100)

    third = save_sample_model(offset=200)

    assert first["version"] == 1
    assert second["version"] == 2
    assert third["version"] == 3

    assert (
        isolated_storage
        / "restaurant_001"
        / "model_v3.joblib"
    ).exists()


def test_models_are_isolated_by_restaurant(isolated_storage):
    first = save_sample_model(
        restaurant_id="restaurant_001"
    )

    second = save_sample_model(
        restaurant_id="restaurant_002"
    )

    assert first["version"] == 1
    assert second["version"] == 1

    first_versions = model_registry.list_model_versions(
        "restaurant_001"
    )

    second_versions = model_registry.list_model_versions(
        "restaurant_002"
    )

    assert len(first_versions) == 1
    assert len(second_versions) == 1


def test_load_latest_model(isolated_storage):
    save_sample_model(offset=0)
    save_sample_model(offset=100)

    result = model_registry.load_model_for_restaurant(
        "restaurant_001"
    )

    assert result["metadata"]["version"] == 2

    predictions = result["model"].predict(
        np.array([[5]])
    )

    assert predictions[0] == pytest.approx(150.0)


def test_load_specific_model_version(isolated_storage):
    save_sample_model(offset=0)
    save_sample_model(offset=100)

    result = model_registry.load_model_for_restaurant(
        restaurant_id="restaurant_001",
        version=1,
    )

    assert result["metadata"]["version"] == 1

    predictions = result["model"].predict(
        np.array([[5]])
    )

    assert predictions[0] == pytest.approx(50.0)


def test_list_model_versions(isolated_storage):
    save_sample_model()
    save_sample_model(offset=100)

    versions = model_registry.list_model_versions(
        "restaurant_001"
    )

    assert len(versions) == 2
    assert versions[0]["version"] == 1
    assert versions[1]["version"] == 2


def test_latest_metadata_returns_none_for_new_restaurant(
    isolated_storage,
):
    result = model_registry.get_latest_model_metadata(
        "restaurant_001"
    )

    assert result is None


def test_latest_metadata_returns_latest_version(isolated_storage):
    save_sample_model()
    save_sample_model(offset=100)

    result = model_registry.get_latest_model_metadata(
        "restaurant_001"
    )

    assert result["version"] == 2
    assert result["model_name"] == "linear_regression"


@pytest.mark.parametrize(
    "restaurant_id",
    [
        "../outside",
        "restaurant/001",
        "",
        "..",
    ],
)
def test_invalid_restaurant_id_is_rejected(
    isolated_storage,
    restaurant_id,
):
    with pytest.raises(ValueError, match="Invalid restaurant ID"):
        model_registry.list_model_versions(restaurant_id)


@pytest.mark.parametrize(
    "metrics",
    [
        {},
        {"mae": float("nan")},
        {"mae": float("inf")},
        {"mae": "invalid"},
    ],
)
def test_invalid_metrics_are_rejected(
    isolated_storage,
    metrics,
):
    with pytest.raises(ValueError):
        model_registry.save_model_for_restaurant(
            restaurant_id="restaurant_001",
            model=create_model(),
            model_name="linear_regression",
            metrics=metrics,
            historical_days=90,
            training_samples=83,
        )


@pytest.mark.parametrize(
    "historical_days, training_samples",
    [
        (0, 83),
        (-1, 83),
        (90, 0),
        (90, -1),
    ],
)
def test_invalid_training_counts_are_rejected(
    isolated_storage,
    historical_days,
    training_samples,
):
    with pytest.raises(ValueError):
        model_registry.save_model_for_restaurant(
            restaurant_id="restaurant_001",
            model=create_model(),
            model_name="linear_regression",
            metrics=sample_metrics(),
            historical_days=historical_days,
            training_samples=training_samples,
        )


def test_loading_model_for_unknown_restaurant_fails(
    isolated_storage,
):
    with pytest.raises(FileNotFoundError):
        model_registry.load_model_for_restaurant(
            "restaurant_999"
        )


def test_loading_nonexistent_model_version_fails(
    isolated_storage,
):
    save_sample_model()

    with pytest.raises(FileNotFoundError):
        model_registry.load_model_for_restaurant(
            restaurant_id="restaurant_001",
            version=10,
        )


def test_loading_missing_artifact_fails(isolated_storage):
    save_sample_model()

    artifact_path = (
        isolated_storage
        / "restaurant_001"
        / "model_v1.joblib"
    )

    artifact_path.unlink()

    with pytest.raises(FileNotFoundError):
        model_registry.load_model_for_restaurant(
            "restaurant_001"
        )


def test_corrupted_metadata_is_rejected(isolated_storage):
    save_sample_model()

    metadata_path = (
        isolated_storage
        / "restaurant_001"
        / "metadata.json"
    )

    metadata_path.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    with pytest.raises(RuntimeError, match="Unable to read model metadata"):
        model_registry.list_model_versions(
            "restaurant_001"
        )
