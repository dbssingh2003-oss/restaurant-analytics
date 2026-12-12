
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_analytics_api_with_valid_csv():
    csv_content = (
        b"order_id,order_date,quantity,unit_price\n"
        b"101,2026-01-01,2,150\n"
        b"102,2026-01-02,3,200\n"
        b"103,2026-01-03,1,100\n"
        b"104,2026-01-04,5,250\n"
        b"105,2026-01-05,2,300\n"
    )

    response = client.post(
        "/api/v1/analytics",
        files={
            "file": (
                "restaurant_sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total_revenue"] == 2850
    assert result["order_count"] == 5
    assert result["average_order_value"] == 570
    assert len(result["daily_revenue"]) == 5


def test_analytics_api_rejects_invalid_dataset():
    csv_content = (
        b"order_id,order_date,quantity\n"
        b"101,2026-01-01,2\n"
    )

    response = client.post(
        "/api/v1/analytics",
        files={
            "file": (
                "invalid_sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 422

    result = response.json()

    assert "unit_price" in result["detail"]["missing_columns"]


def test_analytics_api_rejects_future_order_date():
    future_date = (
        date.today() + timedelta(days=1)
    ).isoformat()

    csv_content = (
        "order_id,order_date,quantity,unit_price\n"
        f"101,{future_date},2,150\n"
    ).encode("utf-8")

    response = client.post(
        "/api/v1/analytics",
        files={
            "file": (
                "future_sales.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 422

    errors = response.json()["detail"]["errors"]

    assert any(
        "future" in error.lower()
        for error in errors
    )

def test_analytics_api_rejects_blank_order_id():
    csv_content = (
        b"order_id,order_date,quantity,unit_price\n"
        b"   ,2026-01-01,2,150\n"
    )

    response = client.post(
        "/api/v1/analytics",
        files={
            "file": (
                "blank_order_id.csv",
                csv_content,
                "text/csv",
            )
        },
    )

    assert response.status_code == 422

    errors = response.json()["detail"]["errors"]

    assert any(
        "order_id" in error.lower()
        for error in errors
    )
