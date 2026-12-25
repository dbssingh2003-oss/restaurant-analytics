
import numpy as np
import pandas as pd
from pandas import DataFrame

from sqlalchemy.orm import Session

from app.ml.revenue_prediction import (
    FEATURE_COLUMNS,
    create_features,
    train_models,
)
from app.schemas.prediction import (
    ModelMetrics,
    RevenueForecastPoint,
    RevenuePredictionResponse,
)
from app.services.column_normalizer import normalize_columns
from app.services.model_registry import (
    load_model_for_restaurant,
    save_model_for_restaurant,
)


REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "quantity",
    "unit_price",
]

SUPPORTED_MODELS = {
    "naive_last_value",
    "linear_regression",
    "random_forest",
}


def _prepare_daily_revenue(df: DataFrame) -> DataFrame:
    """Convert transaction-level sales data into daily revenue."""

    data = normalize_columns(df)

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing_columns:
        raise ValueError(
            "Missing required columns: "
            + ", ".join(missing_columns)
        )

    if data.empty:
        raise ValueError("Dataset contains no data rows.")

    if data[REQUIRED_COLUMNS].isnull().any().any():
        raise ValueError("Required columns contain missing values.")

    data["order_date"] = pd.to_datetime(
        data["order_date"],
        errors="raise",
    ).dt.normalize()

    data["quantity"] = pd.to_numeric(
        data["quantity"],
        errors="raise",
    )

    data["unit_price"] = pd.to_numeric(
        data["unit_price"],
        errors="raise",
    )

    if not np.isfinite(data["quantity"]).all():
        raise ValueError("Quantity must contain finite values.")

    if not np.isfinite(data["unit_price"]).all():
        raise ValueError("Unit price must contain finite values.")

    if (data["quantity"] <= 0).any():
        raise ValueError("Quantity must be greater than zero.")

    if (data["unit_price"] < 0).any():
        raise ValueError("Unit price cannot be negative.")

    data["revenue"] = (
        data["quantity"] * data["unit_price"]
    )

    daily_data = (
        data.groupby("order_date", as_index=False)
        .agg(
            daily_revenue=("revenue", "sum")
        )
        .sort_values("order_date")
        .reset_index(drop=True)
    )

    return daily_data


def _generate_forecast(
    model,
    history: pd.DataFrame,
    forecast_days: int,
) -> list[RevenueForecastPoint]:
    """Generate future revenue predictions recursively."""

    history = history.copy().reset_index(drop=True)

    history["daily_revenue"] = pd.to_numeric(
        history["daily_revenue"],
        errors="raise",
    ).astype(float)

    forecasts = []

    for _ in range(forecast_days):

        next_date = (
            history["order_date"].iloc[-1]
            + pd.Timedelta(days=1)
        )

        previous_revenue = (
            history["daily_revenue"]
            .to_numpy(dtype=float)
        )

        if len(previous_revenue) < 7:
            raise ValueError(
                "At least seven historical days are required."
            )

        features = {
            "day_of_week": next_date.day_of_week,
            "day_of_month": next_date.day,
            "month": next_date.month,
            "day_of_year": next_date.day_of_year,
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

        forecasts.append(
            RevenueForecastPoint(
                forecast_date=next_date.strftime("%Y-%m-%d"),
                predicted_revenue=round(prediction, 2),
            )
        )

        # Feed the prediction into history for the next forecast day.
        history.loc[len(history)] = [
            next_date,
            prediction,
        ]

    return forecasts


def generate_revenue_forecast(
    df: DataFrame,
    filename: str,
    restaurant_id: str,
    forecast_days: int = 7,
    retrain: bool = True,
    db: Session | None = None,
) -> RevenuePredictionResponse:
    """
    Train and register a new model, or reuse a saved restaurant model.

    retrain=True:
        Evaluate all models, select the lowest-MAE model,
        save it as a new version, and generate a forecast.

    retrain=False:
        Load the latest saved model for the restaurant
        and generate a forecast using the uploaded history.
    """

    if not 1 <= forecast_days <= 30:
        raise ValueError(
            "Forecast days must be between 1 and 30."
        )

    daily_data = _prepare_daily_revenue(df)

    calendar_data = create_features(daily_data)

    feature_data = (
        calendar_data
        .dropna(subset=FEATURE_COLUMNS)
        .reset_index(drop=True)
    )

    historical_days = len(calendar_data)
    training_samples = len(feature_data)

    if retrain:

        # Evaluate baseline and ML approaches.
        results = train_models(daily_data)

        # Select the approach with the lowest recursive backtest MAE.
        selected_model_name = min(
            results,
            key=lambda name: results[name]["mae"],
        )

        selected_result = results[selected_model_name]
        selected_model = selected_result["model"]

        # Store the selected model and its evaluation metadata.
        saved_metadata = save_model_for_restaurant(
            restaurant_id=restaurant_id,
            model=selected_model,
            model_name=selected_model_name,
            metrics={
                "mae": selected_result["mae"],
                "rmse": selected_result["rmse"],
                "r2": selected_result["r2"],
            },
            historical_days=historical_days,
            training_samples=training_samples,
            db=db,
        )

        model_version = saved_metadata["version"]
        model_reused = False

        model_metrics = {
            name: ModelMetrics(
                mae=result["mae"],
                rmse=result["rmse"],
                r2=result["r2"],
            )
            for name, result in results.items()
        }

        notes = [
            "A new model version was trained and saved for this restaurant.",
            "Model selection uses the lowest MAE from three recursive seven-day backtests.",
            "Dates without uploaded sales records are treated as zero-revenue days.",
            "This assumes the uploaded dataset covers the complete historical period.",
            "Forecasts are estimates and are not guaranteed future revenue.",
        ]

    else:

        # Reuse the latest registered model.
        saved_model = load_model_for_restaurant(
            restaurant_id=restaurant_id,
            db=db,
        )

        selected_model = saved_model["model"]
        saved_metadata = saved_model["metadata"]

        selected_model_name = saved_metadata["model_name"]
        model_version = saved_metadata["version"]

        if selected_model_name not in SUPPORTED_MODELS:
            raise RuntimeError(
                "Saved model type is not supported."
            )

        saved_metrics = saved_metadata["metrics"]

        model_metrics = {
            selected_model_name: ModelMetrics(
                mae=saved_metrics["mae"],
                rmse=saved_metrics["rmse"],
                r2=saved_metrics["r2"],
            )
        }

        model_reused = True

        notes = [
            "The latest saved model version was loaded for this restaurant.",
            "Historical sales data was uploaded again to generate the forecast.",
            "Stored evaluation metrics belong to the saved model's original training and validation run.",
            "Dates without uploaded sales records are treated as zero-revenue days.",
            "This assumes the uploaded dataset covers the complete historical period.",
            "Forecasts are estimates and are not guaranteed future revenue.",
        ]

    history = calendar_data[
        ["order_date", "daily_revenue"]
    ].copy()

    forecasts = _generate_forecast(
        model=selected_model,
        history=history,
        forecast_days=forecast_days,
    )

    return RevenuePredictionResponse(
        filename=filename,
        restaurant_id=restaurant_id,
        selected_model=selected_model_name,
        model_version=model_version,
        model_reused=model_reused,
        historical_days=historical_days,
        training_samples=training_samples,
        forecast_days=forecast_days,
        model_metrics=model_metrics,
        forecast=forecasts,
        notes=notes,
    )
