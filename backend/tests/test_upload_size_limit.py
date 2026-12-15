
import importlib
import io

import pytest
from fastapi import HTTPException, UploadFile

from app.core.config import MAX_UPLOAD_SIZE_BYTES


router_module = importlib.import_module("app.api.router")


CSV_CONTENT = (
    b"order_id,order_date,quantity,unit_price\n"
    b"101,2026-01-01,2,150\n"
)


def create_upload_file(content: bytes) -> UploadFile:
    """Create an in-memory CSV upload for testing."""
    return UploadFile(
        filename="sales.csv",
        file=io.BytesIO(content),
    )


def test_configured_upload_limit_is_10_mb():
    assert MAX_UPLOAD_SIZE_BYTES == 10 * 1024 * 1024


def test_read_csv_rejects_file_above_limit(monkeypatch):
    """Files larger than the configured limit must be rejected."""

    monkeypatch.setattr(
        router_module,
        "MAX_UPLOAD_SIZE_BYTES",
        len(CSV_CONTENT) - 1,
    )

    upload_file = create_upload_file(CSV_CONTENT)

    with pytest.raises(HTTPException) as exc_info:
        router_module._read_csv_file(upload_file)

    assert exc_info.value.status_code == 413


def test_read_csv_accepts_file_at_size_limit(monkeypatch):
    """A file exactly at the configured limit must be accepted."""

    monkeypatch.setattr(
        router_module,
        "MAX_UPLOAD_SIZE_BYTES",
        len(CSV_CONTENT),
    )

    upload_file = create_upload_file(CSV_CONTENT)

    dataframe = router_module._read_csv_file(upload_file)

    assert len(dataframe) == 1
    assert list(dataframe.columns) == [
        "order_id",
        "order_date",
        "quantity",
        "unit_price",
    ]
