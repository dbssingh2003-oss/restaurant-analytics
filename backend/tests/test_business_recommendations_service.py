
import pandas as pd
import pytest

from app.services.business_recommendations_service import (
    calculate_business_recommendations,
)


@pytest.fixture
def sales_data():
    return pd.DataFrame(
        {
            "order_id": [1, 2, 3, 4],
            "order_date": [
                "2026-01-01",
                "2026-01-02",
                "2026-01-03",
                "2026-01-04",
            ],
            "product_name": [
                "Pizza",
                "Burger",
                "Pasta",
                "Pizza",
            ],
            "category": [
                "Main Course",
                "Fast Food",
                "Main Course",
                "Main Course",
            ],
            "quantity": [2, 1, 1, 1],
            "unit_price": [200, 100, 150, 200],
        }
    )


def test_calculates_business_recommendations(sales_data):
    result = calculate_business_recommendations(
        df=sales_data,
        dataset_id="dataset-123",
        filename="sales.csv",
    )

    assert result.dataset_id == "dataset-123"
    assert result.filename == "sales.csv"
    assert result.total_recommendations > 0
    assert result.recommendations
    assert result.insights_summary
    assert result.limitations


def test_identifies_highest_revenue_product(sales_data):
    result = calculate_business_recommendations(
        df=sales_data,
        dataset_id="dataset-123",
        filename="sales.csv",
    )

    top_product = next(
        item
        for item in result.recommendations
        if item.title == "Your highest-revenue product"
    )

    assert "Pizza" in top_product.description
    assert "600.00" in top_product.supporting_metric


def test_identifies_lower_revenue_product(sales_data):
    result = calculate_business_recommendations(
        df=sales_data,
        dataset_id="dataset-123",
        filename="sales.csv",
    )

    lower_product = next(
        (
            item
            for item in result.recommendations
            if item.title == "Review lower-revenue products"
        ),
        None,
    )

    assert lower_product is not None
    assert "Burger" in lower_product.description


def test_identifies_highest_revenue_category(sales_data):
    result = calculate_business_recommendations(
        df=sales_data,
        dataset_id="dataset-123",
        filename="sales.csv",
    )

    top_category = next(
        item
        for item in result.recommendations
        if item.title == "Your leading revenue category"
    )

    assert "Main Course" in top_category.description
    assert "750.00" in top_category.supporting_metric


def test_supports_missing_product_column():
    df = pd.DataFrame(
        {
            "order_id": [1, 2],
            "order_date": ["2026-01-01", "2026-01-02"],
            "quantity": [2, 1],
            "unit_price": [100, 200],
        }
    )

    result = calculate_business_recommendations(
        df=df,
        dataset_id="dataset-123",
        filename="sales.csv",
    )

    assert any(
        "No product_name column" in item
        for item in result.limitations
    )


def test_supports_column_aliases():
    df = pd.DataFrame(
        {
            "OrderID": [1, 2],
            "Date": ["2026-01-01", "2026-01-02"],
            "Product": ["Pizza", "Burger"],
            "CategoryName": ["Food", "Food"],
            "Qty": [2, 1],
            "Price": [100, 200],
        }
    )

    result = calculate_business_recommendations(
        df=df,
        dataset_id="dataset-123",
        filename="sales.csv",
    )

    assert result.total_recommendations > 0


def test_rejects_empty_dataset():
    df = pd.DataFrame()

    with pytest.raises(ValueError, match="no rows"):
        calculate_business_recommendations(
            df=df,
            dataset_id="dataset-123",
            filename="sales.csv",
        )


def test_rejects_missing_required_columns():
    df = pd.DataFrame(
        {
            "order_id": [1],
            "quantity": [2],
        }
    )

    with pytest.raises(
        ValueError,
        match="Missing required columns",
    ):
        calculate_business_recommendations(
            df=df,
            dataset_id="dataset-123",
            filename="sales.csv",
        )


def test_rejects_dataset_without_valid_sales():
    df = pd.DataFrame(
        {
            "order_id": [1],
            "order_date": ["2026-01-01"],
            "quantity": [0],
            "unit_price": [100],
        }
    )

    with pytest.raises(
        ValueError,
        match="no valid sales records",
    ):
        calculate_business_recommendations(
            df=df,
            dataset_id="dataset-123",
            filename="sales.csv",
        )


def test_recommendation_count_matches_list_length(sales_data):
    result = calculate_business_recommendations(
        df=sales_data,
        dataset_id="dataset-123",
        filename="sales.csv",
    )

    assert result.total_recommendations == len(
        result.recommendations
    )
