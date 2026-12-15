
import numpy as np
import pandas as pd
import pytest

from sklearn.linear_model import LinearRegression

from app.ml.revenue_prediction import (
    BACKTEST_HORIZON,
    VALIDATION_SPLITS,
    NaiveLastValueRegressor,
    create_features,
    train_models,
    save_model,
    load_model,
)


def test_create_features_fills_missing_calendar_dates():
    daily_data = pd.DataFrame({
        "order_date": [
            "2026-01-01",
            "2026-01-02",
            "2026-01-04",
            "2026-01-05",
            "2026-01-06",
            "2026-01-07",
            "2026-01-08",
            "2026-01-09",
            "2026-01-10",
        ],
        "daily_revenue": [
            100, 200, 400, 500, 600, 700, 800, 900, 1000
        ],
    })

    result = create_features(daily_data)

    jan_3 = result.loc[
        result["order_date"] == pd.Timestamp("2026-01-03")
    ].iloc[0]

    assert jan_3["daily_revenue"] == 0

    jan_4 = result.loc[
        result["order_date"] == pd.Timestamp("2026-01-04")
    ].iloc[0]

    assert jan_4["lag_1"] == 0

    jan_8 = result.loc[
        result["order_date"] == pd.Timestamp("2026-01-08")
    ].iloc[0]

    assert jan_8["lag_7"] == 100

    expected_mean = (
        100 + 200 + 0 + 400 + 500 + 600 + 700
    ) / 7

    assert jan_8["rolling_mean_7"] == pytest.approx(
        expected_mean
    )


def test_create_features_rejects_missing_columns():
    data = pd.DataFrame({
        "order_date": ["2026-01-01"],
    })

    with pytest.raises(ValueError):
        create_features(data)


def test_create_features_rejects_empty_dataset():
    data = pd.DataFrame(columns=[
        "order_date",
        "daily_revenue",
    ])

    with pytest.raises(ValueError):
        create_features(data)


def test_create_features_rejects_negative_revenue():
    data = pd.DataFrame({
        "order_date": ["2026-01-01"],
        "daily_revenue": [-100],
    })

    with pytest.raises(ValueError):
        create_features(data)


def test_create_features_rejects_duplicate_dates():
    data = pd.DataFrame({
        "order_date": [
            "2026-01-01",
            "2026-01-01",
        ],
        "daily_revenue": [100, 200],
    })

    with pytest.raises(ValueError):
        create_features(data)


def test_naive_model_predicts_previous_day_revenue():
    model = NaiveLastValueRegressor()

    X = pd.DataFrame({
        "lag_1": [100, 200, 300],
        "lag_7": [50, 60, 70],
    })

    y = [110, 210, 310]

    model.fit(X, y)

    predictions = model.predict(X)

    np.testing.assert_array_equal(
        predictions,
        np.array([100, 200, 300]),
    )


def test_train_models_rejects_insufficient_data():
    data = pd.DataFrame({
        "order_date": pd.date_range(
            start="2026-01-01",
            periods=3,
            freq="D",
        ),
        "daily_revenue": [100, 200, 300],
    })

    with pytest.raises(
        ValueError,
        match="Insufficient historical data",
    ):
        train_models(data)


def test_train_models_rejects_insufficient_usable_samples():
    data = pd.DataFrame({
        "order_date": pd.date_range(
            start="2026-01-01",
            periods=25,
            freq="D",
        ),
        "daily_revenue": [
            1000 + i * 20
            for i in range(25)
        ],
    })

    with pytest.raises(
        ValueError,
        match="Insufficient historical data",
    ):
        train_models(data)


def test_train_models_uses_recursive_seven_day_backtesting():
    data = pd.DataFrame({
        "order_date": pd.date_range(
            start="2026-01-01",
            periods=60,
            freq="D",
        ),
        "daily_revenue": [
            1000 + (i * 20) + ((i % 7) * 50)
            for i in range(60)
        ],
    })

    results = train_models(data)

    assert set(results.keys()) == {
        "naive_last_value",
        "linear_regression",
        "random_forest",
    }

    expected_validation_rows = (
        VALIDATION_SPLITS * BACKTEST_HORIZON
    )

    assert expected_validation_rows == 21

    for result in results.values():
        assert result["model"] is not None

        assert result["mae"] >= 0
        assert result["rmse"] >= 0

        assert np.isfinite(result["mae"])
        assert np.isfinite(result["rmse"])

        assert result["folds"] == VALIDATION_SPLITS
        assert result["backtest_horizon"] == BACKTEST_HORIZON

        assert len(result["predictions"]) == expected_validation_rows
        assert len(result["actual"]) == expected_validation_rows

        assert result["r2"] is None or np.isfinite(result["r2"])


def test_save_and_load_model(tmp_path):
    model = LinearRegression()

    X = np.array([[1], [2], [3], [4]])
    y = np.array([10, 20, 30, 40])

    model.fit(X, y)

    model_path = (
        tmp_path / "models" / "revenue_model.joblib"
    )

    save_model(model, model_path)

    loaded_model = load_model(model_path)

    original_predictions = model.predict(X)
    loaded_predictions = loaded_model.predict(X)

    np.testing.assert_allclose(
        original_predictions,
        loaded_predictions,
    )


def test_load_model_rejects_missing_file(tmp_path):
    missing_path = tmp_path / "missing_model.joblib"

    with pytest.raises(FileNotFoundError):
        load_model(missing_path)
