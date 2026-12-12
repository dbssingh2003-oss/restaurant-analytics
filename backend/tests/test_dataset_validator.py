
import pandas as pd

from app.services.dataset_validator import validate_dataset


def test_valid_dataset():
    df = pd.DataFrame({
        "order_id": [101, 102],
        "order_date": ["2026-01-01", "2026-01-02"],
        "quantity": [2, 3],
        "unit_price": [150, 200],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is True
    assert result.row_count == 2
    assert result.errors == []


def test_missing_required_column():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["2026-01-01"],
        "quantity": [2],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert "unit_price" in result.missing_columns


def test_empty_dataset():
    df = pd.DataFrame(columns=[
        "order_id",
        "order_date",
        "quantity",
        "unit_price",
    ])

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert result.row_count == 0


def test_invalid_date():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["invalid-date"],
        "quantity": [2],
        "unit_price": [150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "invalid dates" in error
        for error in result.errors
    )


def test_zero_quantity():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["2026-01-01"],
        "quantity": [0],
        "unit_price": [150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert "Quantity must be greater than zero." in result.errors


def test_negative_unit_price():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["2026-01-01"],
        "quantity": [2],
        "unit_price": [-150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert "Unit price cannot be negative." in result.errors


def test_non_numeric_quantity():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["2026-01-01"],
        "quantity": ["abc"],
        "unit_price": [150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "non-numeric" in error
        for error in result.errors
    )


def test_missing_order_id():
    df = pd.DataFrame({
        "order_id": [101, None],
        "order_date": ["2026-01-01", "2026-01-02"],
        "quantity": [2, 3],
        "unit_price": [150, 200],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "order_id" in error.lower()
        for error in result.errors
    )


def test_duplicate_column_names_after_normalization():
    df = pd.DataFrame(
        [[101, 999, "2026-01-01", 2, 150]],
        columns=[
            "order_id",
            " Order_ID ",
            "order_date",
            "quantity",
            "unit_price",
        ],
    )

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "duplicate" in error.lower()
        for error in result.errors
    )

def test_infinite_quantity():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["2026-01-01"],
        "quantity": [float("inf")],
        "unit_price": [150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "infinite" in error.lower()
        for error in result.errors
    )

def test_infinite_unit_price():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["2026-01-01"],
        "quantity": [2],
        "unit_price": [float("inf")],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "infinite" in error.lower()
        for error in result.errors
    )

def test_blank_order_id():
    df = pd.DataFrame({
        "order_id": ["   "],
        "order_date": ["2026-01-01"],
        "quantity": [2],
        "unit_price": [150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "order_id" in error.lower()
        for error in result.errors
    )
def test_blank_order_date():
    df = pd.DataFrame({
        "order_id": [101],
        "order_date": ["   "],
        "quantity": [2],
        "unit_price": [150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "order_date" in error.lower()
        for error in result.errors
    )
 
def test_future_order_date():
    future_date = (
        pd.Timestamp.now().normalize()
        + pd.Timedelta(days=1)
    ).strftime("%Y-%m-%d")

    df = pd.DataFrame({
        "order_id": [101],
        "order_date": [future_date],
        "quantity": [2],
        "unit_price": [150],
    })

    result = validate_dataset(df, "sales.csv")

    assert result.is_valid is False
    assert any(
        "future" in error.lower()
        for error in result.errors
    )
 
def test_dataset_accepts_common_restaurant_column_aliases():
    df = pd.DataFrame({
        "Order_ID": ["ORD-004"],
        "Date": ["2023-10-02"],
        "Item_Name": ["Cola"],
        "Category": ["Beverage"],
        "Region": ["Downtown"],
        "Price": [3.0],
        "Quantity": [4],
        "Revenue": [12.0],
        "Rating": [3.5],
        "Payment_Method": ["Mobile Wallet"],
    })

    result = validate_dataset(df, "filtered_data.csv")

    assert result.is_valid is True
    assert result.missing_columns == []
  