
from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "quantity",
    "unit_price",
]


def prepare_daily_revenue(file_path: str | Path) -> pd.DataFrame:
    """
    Load restaurant sales data and prepare daily revenue records.

    Returns:
        DataFrame containing order_date, daily_revenue,
        total_orders, and total_quantity.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset not found: {file_path}")

    df = pd.read_csv(file_path)

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    if df[REQUIRED_COLUMNS].isnull().any().any():
        raise ValueError("Required columns contain missing values.")

    df["order_date"] = pd.to_datetime(
        df["order_date"], errors="raise"
    )

    if (df["quantity"] <= 0).any():
        raise ValueError("Quantity must be greater than zero.")

    if (df["unit_price"] < 0).any():
        raise ValueError("Unit price cannot be negative.")

    df["revenue"] = df["quantity"] * df["unit_price"]

    daily_revenue = (
        df.groupby("order_date", as_index=False)
        .agg(
            daily_revenue=("revenue", "sum"),
            total_orders=("order_id", "nunique"),
            total_quantity=("quantity", "sum"),
        )
        .sort_values("order_date")
        .reset_index(drop=True)
    )

    return daily_revenue
