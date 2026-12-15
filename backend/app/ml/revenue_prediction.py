
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


FEATURE_COLUMNS = [
    "day_of_week",
    "day_of_month",
    "month",
    "day_of_year",
    "lag_1",
    "lag_7",
    "rolling_mean_7",
]

BACKTEST_HORIZON = 7
VALIDATION_SPLITS = 3
MIN_TRAINING_SAMPLES = 31


class NaiveLastValueRegressor:
    """Use the latest available daily revenue as the prediction."""

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if "lag_1" not in X.columns:
            raise ValueError("Feature 'lag_1' is required.")

        return X["lag_1"].to_numpy(dtype=float)


def create_features(daily_data: pd.DataFrame) -> pd.DataFrame:
    """Create calendar-based time-series features."""

    required = {"order_date", "daily_revenue"}

    if not required.issubset(daily_data.columns):
        raise ValueError(
            f"Dataset must contain columns: {required}"
        )

    df = daily_data.copy()

    df["order_date"] = pd.to_datetime(
        df["order_date"],
        errors="raise",
    ).dt.normalize()

    df["daily_revenue"] = pd.to_numeric(
        df["daily_revenue"],
        errors="raise",
    )

    if df.empty:
        raise ValueError("Dataset cannot be empty.")

    if df["order_date"].isnull().any():
        raise ValueError("Order dates contain missing values.")

    if df["daily_revenue"].isnull().any():
        raise ValueError("Daily revenue contains missing values.")

    if not np.isfinite(df["daily_revenue"]).all():
        raise ValueError("Daily revenue must contain finite values.")

    if (df["daily_revenue"] < 0).any():
        raise ValueError("Daily revenue cannot be negative.")

    if df["order_date"].duplicated().any():
        raise ValueError("Duplicate dates are not allowed.")

    df = df.set_index("order_date").sort_index()

    full_dates = pd.date_range(
        start=df.index.min(),
        end=df.index.max(),
        freq="D",
    )

    df = df.reindex(full_dates)
    df.index.name = "order_date"

    # Assumption: missing dates genuinely represent zero-sales days.
    df["daily_revenue"] = df["daily_revenue"].fillna(0)

    df = df.reset_index()

    df["day_of_week"] = df["order_date"].dt.day_of_week
    df["day_of_month"] = df["order_date"].dt.day
    df["month"] = df["order_date"].dt.month
    df["day_of_year"] = df["order_date"].dt.day_of_year

    df["lag_1"] = df["daily_revenue"].shift(1)
    df["lag_7"] = df["daily_revenue"].shift(7)

    df["rolling_mean_7"] = (
        df["daily_revenue"]
        .shift(1)
        .rolling(window=7)
        .mean()
    )

    return df


def _build_models() -> dict:
    """Create fresh model factories."""

    return {
        "naive_last_value": NaiveLastValueRegressor,

        "linear_regression": lambda: Pipeline([
            ("scaler", StandardScaler()),
            ("model", LinearRegression()),
        ]),

        "random_forest": lambda: RandomForestRegressor(
            n_estimators=200,
            random_state=42,
            max_depth=8,
            n_jobs=1,
        ),
    }


def _predict_recursively(
    model,
    history: pd.DataFrame,
    forecast_dates: list,
) -> list[float]:
    """Generate consecutive forecasts without using actual future revenue."""

    history = history.copy().reset_index(drop=True)

    history["daily_revenue"] = pd.to_numeric(
        history["daily_revenue"],
        errors="raise",
    ).astype(float)

    predictions = []

    for forecast_date in forecast_dates:

        previous_revenue = history[
            "daily_revenue"
        ].to_numpy(dtype=float)

        if len(previous_revenue) < 7:
            raise ValueError(
                "At least seven historical days are required."
            )

        features = {
            "day_of_week": forecast_date.day_of_week,
            "day_of_month": forecast_date.day,
            "month": forecast_date.month,
            "day_of_year": forecast_date.day_of_year,
            "lag_1": previous_revenue[-1],
            "lag_7": previous_revenue[-7],
            "rolling_mean_7": float(
                np.mean(previous_revenue[-7:])
            ),
        }

        input_data = pd.DataFrame(
            [features],
            columns=FEATURE_COLUMNS,
        )

        prediction = float(
            model.predict(input_data)[0]
        )

        prediction = max(0.0, prediction)

        predictions.append(prediction)

        history.loc[len(history)] = [
            forecast_date,
            prediction,
        ]

    return predictions


def train_models(daily_data: pd.DataFrame) -> dict:
    """Evaluate models using recursive seven-day backtesting."""

    calendar_data = create_features(daily_data)

    feature_data = (
        calendar_data
        .dropna(subset=FEATURE_COLUMNS)
        .reset_index(drop=True)
    )

    if len(feature_data) < MIN_TRAINING_SAMPLES:
        raise ValueError(
            "Insufficient historical data after feature creation. "
            f"At least {MIN_TRAINING_SAMPLES} usable daily records "
            "are required for three seven-day backtesting folds."
        )

    X = feature_data[FEATURE_COLUMNS]
    y = feature_data["daily_revenue"].astype(float)

    splitter = TimeSeriesSplit(
        n_splits=VALIDATION_SPLITS,
        test_size=BACKTEST_HORIZON,
    )

    model_factories = _build_models()

    predictions_by_model = {
        name: []
        for name in model_factories
    }

    all_actual_values = []

    for train_indices, validation_indices in splitter.split(X):

        train_data = feature_data.iloc[train_indices]
        validation_data = feature_data.iloc[validation_indices]

        X_train = train_data[FEATURE_COLUMNS]
        y_train = train_data["daily_revenue"].astype(float)

        first_validation_date = (
            validation_data["order_date"].iloc[0]
        )

        last_training_date = (
            train_data["order_date"].iloc[-1]
        )

        fold_history = calendar_data.loc[
            calendar_data["order_date"] <= last_training_date,
            ["order_date", "daily_revenue"],
        ].copy()

        validation_dates = (
            validation_data["order_date"].tolist()
        )

        actual_values = (
            validation_data["daily_revenue"]
            .astype(float)
            .tolist()
        )

        if (
            first_validation_date
            != last_training_date + pd.Timedelta(days=1)
        ):
            raise ValueError(
                "Validation dates must immediately follow training dates."
            )

        if len(validation_dates) != BACKTEST_HORIZON:
            raise ValueError(
                "Each validation fold must contain exactly seven days."
            )

        all_actual_values.extend(actual_values)

        for model_name, model_factory in model_factories.items():

            model = model_factory()

            model.fit(
                X_train,
                y_train,
            )

            predictions = _predict_recursively(
                model=model,
                history=fold_history,
                forecast_dates=validation_dates,
            )

            predictions_by_model[model_name].extend(
                predictions
            )

    actual = np.asarray(
        all_actual_values,
        dtype=float,
    )

    results = {}

    for model_name, model_factory in model_factories.items():

        predictions = np.asarray(
            predictions_by_model[model_name],
            dtype=float,
        )

        mae = mean_absolute_error(actual, predictions)

        rmse = np.sqrt(
            mean_squared_error(actual, predictions)
        )

        r2 = (
            float(r2_score(actual, predictions))
            if len(actual) >= 2
            else None
        )

        final_model = model_factory()

        final_model.fit(X, y)

        results[model_name] = {
            "model": final_model,
            "mae": float(mae),
            "rmse": float(rmse),
            "r2": r2,
            "predictions": predictions.tolist(),
            "actual": actual.tolist(),
            "folds": VALIDATION_SPLITS,
            "backtest_horizon": BACKTEST_HORIZON,
        }

    return results


def save_model(model, file_path: str | Path) -> None:
    """Save a trained model."""

    file_path = Path(file_path)

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    joblib.dump(model, file_path)


def load_model(file_path: str | Path):
    """Load a saved model."""

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"Model not found: {file_path}"
        )

    return joblib.load(file_path)
