
from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = [
    "order_id",
    "order_date",
    "quantity",
    "unit_price",
    "product_name",
    "category",
]


def analyze_sales(file_path: str | Path, top_n: int = 5) -> dict:
    """
    Perform exploratory data analysis on restaurant sales data.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset not found: {file_path}")

    if top_n <= 0:
        raise ValueError("top_n must be greater than zero.")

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
        raise ValueError("Dataset contains missing values.")

    df["order_date"] = pd.to_datetime(
        df["order_date"], errors="raise"
    )

    df["quantity"] = pd.to_numeric(
        df["quantity"], errors="raise"
    )

    df["unit_price"] = pd.to_numeric(
        df["unit_price"], errors="raise"
    )

    if (df["quantity"] <= 0).any():
        raise ValueError("Quantity must be greater than zero.")

    if (df["unit_price"] < 0).any():
        raise ValueError("Unit price cannot be negative.")

    # Calculate revenue for each sales record
    df["revenue"] = df["quantity"] * df["unit_price"]

    # Daily revenue analysis
    daily_revenue = (
        df.groupby("order_date", as_index=False)
        .agg(
            daily_revenue=("revenue", "sum"),
            total_orders=("order_id", "nunique"),
        )
        .sort_values("order_date")
    )

    # Product revenue analysis
    top_products = (
        df.groupby("product_name", as_index=False)
        .agg(
            total_revenue=("revenue", "sum"),
            total_quantity=("quantity", "sum"),
        )
        .sort_values("total_revenue", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )

    # Category revenue analysis
    category_revenue = (
        df.groupby("category", as_index=False)
        .agg(total_revenue=("revenue", "sum"))
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )

    # Products ranked by quantity sold
    top_quantity_products = (
        df.groupby("product_name", as_index=False)
        .agg(total_quantity=("quantity", "sum"))
        .sort_values("total_quantity", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )

    total_revenue = df["revenue"].sum()
    total_days = len(daily_revenue)

    summary = {
        "total_revenue": float(total_revenue),
        "average_daily_revenue": float(
            daily_revenue["daily_revenue"].mean()
        ),
        "total_orders": int(df["order_id"].nunique()),
        "total_quantity": int(df["quantity"].sum()),
        "total_days": int(total_days),
    }

    return {
        "summary": summary,
        "daily_revenue": daily_revenue,
        "top_products": top_products,
        "category_revenue": category_revenue,
        "top_quantity_products": top_quantity_products,
    }

