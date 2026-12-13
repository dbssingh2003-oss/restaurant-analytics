
import pandas as pd
import pytest

from app.ml.exploratory_analysis import analyze_sales


def test_analyze_sales_summary(tmp_path):
    data = {
        "order_id": [1, 1, 2],
        "order_date": [
            "2026-02-01",
            "2026-02-01",
            "2026-02-02",
        ],
        "quantity": [2, 1, 3],
        "unit_price": [100, 50, 200],
        "product_name": [
            "Burger",
            "Fries",
            "Pizza",
        ],
        "category": [
            "Main Course",
            "Sides",
            "Main Course",
        ],
    }

    file_path = tmp_path / "sales.csv"
    pd.DataFrame(data).to_csv(file_path, index=False)

    result = analyze_sales(file_path)

    assert result["summary"]["total_revenue"] == 850
    assert result["summary"]["total_orders"] == 2
    assert result["summary"]["total_quantity"] == 6
    assert result["summary"]["total_days"] == 2
    assert result["summary"]["average_daily_revenue"] == 425


def test_top_product_by_revenue(tmp_path):
    data = {
        "order_id": [1, 2],
        "order_date": ["2026-02-01", "2026-02-01"],
        "quantity": [2, 1],
        "unit_price": [100, 300],
        "product_name": ["Burger", "Pizza"],
        "category": ["Main Course", "Main Course"],
    }

    file_path = tmp_path / "sales.csv"
    pd.DataFrame(data).to_csv(file_path, index=False)

    result = analyze_sales(file_path)

    assert result["top_products"].iloc[0]["product_name"] == "Pizza"
    assert result["top_products"].iloc[0]["total_revenue"] == 300


def test_missing_required_columns(tmp_path):
    data = {
        "order_id": [1],
        "order_date": ["2026-02-01"],
    }

    file_path = tmp_path / "sales.csv"
    pd.DataFrame(data).to_csv(file_path, index=False)

    with pytest.raises(ValueError, match="Missing required columns"):
        analyze_sales(file_path)


def test_missing_dataset():
    with pytest.raises(FileNotFoundError):
        analyze_sales("nonexistent.csv")


def test_invalid_top_n(tmp_path):
    data = {
        "order_id": [1],
        "order_date": ["2026-02-01"],
        "quantity": [1],
        "unit_price": [100],
        "product_name": ["Burger"],
        "category": ["Main Course"],
    }

    file_path = tmp_path / "sales.csv"
    pd.DataFrame(data).to_csv(file_path, index=False)

    with pytest.raises(ValueError, match="top_n"):
        analyze_sales(file_path, top_n=0)
