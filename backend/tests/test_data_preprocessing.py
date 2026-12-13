
import pandas as pd
import pytest

from app.ml.data_preprocessing import prepare_daily_revenue


def test_prepare_daily_revenue_success(tmp_path):
    data = {
        "order_id": [1, 1, 2],
        "order_date": [
            "2026-02-01",
            "2026-02-01",
            "2026-02-02",
        ],
        "quantity": [2, 1, 3],
        "unit_price": [100, 50, 200],
    }

    df = pd.DataFrame(data)
    file_path = tmp_path / "sales.csv"
    df.to_csv(file_path, index=False)

    result = prepare_daily_revenue(file_path)

    assert len(result) == 2
    assert result["daily_revenue"].tolist() == [250, 600]
    assert result["total_orders"].tolist() == [1, 1]
    assert result["total_quantity"].tolist() == [3, 3]


def test_missing_required_columns(tmp_path):
    df = pd.DataFrame({
        "order_id": [1],
        "order_date": ["2026-02-01"],
    })

    file_path = tmp_path / "sales.csv"
    df.to_csv(file_path, index=False)

    with pytest.raises(ValueError, match="Missing required columns"):
        prepare_daily_revenue(file_path)


def test_missing_file():
    with pytest.raises(FileNotFoundError):
        prepare_daily_revenue("nonexistent.csv")


def test_invalid_quantity(tmp_path):
    df = pd.DataFrame({
        "order_id": [1],
        "order_date": ["2026-02-01"],
        "quantity": [0],
        "unit_price": [100],
    })

    file_path = tmp_path / "sales.csv"
    df.to_csv(file_path, index=False)

    with pytest.raises(ValueError, match="Quantity"):
        prepare_daily_revenue(file_path)


def test_negative_unit_price(tmp_path):
    df = pd.DataFrame({
        "order_id": [1],
        "order_date": ["2026-02-01"],
        "quantity": [2],
        "unit_price": [-100],
    })

    file_path = tmp_path / "sales.csv"
    df.to_csv(file_path, index=False)

    with pytest.raises(ValueError, match="Unit price"):
        prepare_daily_revenue(file_path)
