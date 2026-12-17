
from pydantic import BaseModel


class DatasetOverview(BaseModel):
    dataset_id: str
    filename: str
    row_count: int
    column_count: int
    file_size_bytes: int


class DatasetDateRange(BaseModel):
    first_order_date: str | None
    last_order_date: str | None


class DatasetRevenueMetrics(BaseModel):
    total_revenue: float
    total_quantity: float
    total_orders: int
    average_order_value: float


class DatasetDataQuality(BaseModel):
    missing_values: dict[str, int]
    invalid_values: dict[str, int]
    total_missing_values: int
    total_invalid_values: int
    status: str


class DatasetInsightsResponse(BaseModel):
    overview: DatasetOverview
    date_range: DatasetDateRange
    revenue: DatasetRevenueMetrics
    data_quality: DatasetDataQuality
