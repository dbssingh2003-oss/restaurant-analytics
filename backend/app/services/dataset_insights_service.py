
import numpy as np
import pandas as pd

from app.services.column_normalizer import normalize_columns


REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "quantity",
    "unit_price",
]


def _clean_missing_values(series: pd.Series) -> pd.Series:
    """Treat empty and whitespace-only strings as missing values."""

    cleaned = series.copy()

    if pd.api.types.is_object_dtype(cleaned):
        cleaned = cleaned.replace(
            r"^\s*$",
            pd.NA,
            regex=True,
        )

    return cleaned


def calculate_dataset_insights(df: pd.DataFrame) -> dict:
    """Calculate overview, date, revenue, and quality metrics."""

    if df.empty:
        raise ValueError("The stored dataset contains no rows.")

    normalized_df = normalize_columns(df)

    missing_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column not in normalized_df.columns
    ]

    if missing_columns:
        raise ValueError(
            "The stored dataset is missing required columns: "
            + ", ".join(missing_columns)
        )

    cleaned = normalized_df.copy()

    missing_values = {}

    for column in cleaned.columns:
        cleaned[column] = _clean_missing_values(cleaned[column])
        missing_values[column] = int(
            cleaned[column].isna().sum()
        )

    order_dates = pd.to_datetime(
        cleaned["order_date"],
        errors="coerce",
    )

    quantities = pd.to_numeric(
        cleaned["quantity"],
        errors="coerce",
    )

    unit_prices = pd.to_numeric(
        cleaned["unit_price"],
        errors="coerce",
    )

    invalid_dates = (
        cleaned["order_date"].notna()
        & order_dates.isna()
    )

    invalid_quantities = (
        cleaned["quantity"].notna()
        & (
            quantities.isna()
            | ~np.isfinite(quantities.fillna(0))
            | (quantities <= 0)
        )
    )

    invalid_prices = (
        cleaned["unit_price"].notna()
        & (
            unit_prices.isna()
            | ~np.isfinite(unit_prices.fillna(0))
            | (unit_prices < 0)
        )
    )

    invalid_values = {
        "order_date": int(invalid_dates.sum()),
        "quantity": int(invalid_quantities.sum()),
        "unit_price": int(invalid_prices.sum()),
    }

    valid_order_ids = cleaned["order_id"].dropna()

    valid_numeric_rows = (
        quantities.notna()
        & unit_prices.notna()
        & np.isfinite(quantities.fillna(0))
        & np.isfinite(unit_prices.fillna(0))
        & (quantities > 0)
        & (unit_prices >= 0)
    )

    valid_revenue = (
        quantities[valid_numeric_rows]
        * unit_prices[valid_numeric_rows]
    )

    total_revenue = float(valid_revenue.sum())

    total_quantity = float(
        quantities[valid_numeric_rows].sum()
    )

    total_orders = int(valid_order_ids.nunique())

    average_order_value = (
        total_revenue / total_orders
        if total_orders > 0
        else 0.0
    )

    valid_dates = order_dates.dropna()

    first_order_date = (
        valid_dates.min().date().isoformat()
        if not valid_dates.empty
        else None
    )

    last_order_date = (
        valid_dates.max().date().isoformat()
        if not valid_dates.empty
        else None
    )

    total_missing_values = sum(missing_values.values())
    total_invalid_values = sum(invalid_values.values())

    quality_status = (
        "good"
        if total_missing_values == 0
        and total_invalid_values == 0
        else "needs_attention"
    )

    return {
        "date_range": {
            "first_order_date": first_order_date,
            "last_order_date": last_order_date,
        },
        "revenue": {
            "total_revenue": round(total_revenue, 2),
            "total_quantity": round(total_quantity, 2),
            "total_orders": total_orders,
            "average_order_value": round(
                average_order_value,
                2,
            ),
        },
        "data_quality": {
            "missing_values": missing_values,
            "invalid_values": invalid_values,
            "total_missing_values": total_missing_values,
            "total_invalid_values": total_invalid_values,
            "status": quality_status,
        },
    }
