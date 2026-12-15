
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DatasetValidationResponse(BaseModel):
    filename: str
    is_valid: bool
    row_count: int
    column_count: int

    missing_columns: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    dataset_id: str
    restaurant_id: str
    original_filename: str
    row_count: int
    column_count: int
    file_size_bytes: int
    created_at: datetime
