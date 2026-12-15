
from pydantic import BaseModel, Field


class ModelVersionMetadata(BaseModel):
    version: int = Field(ge=1)
    model_name: str
    artifact: str
    created_at: str
    historical_days: int = Field(gt=0)
    training_samples: int = Field(gt=0)
    metrics: dict[str, float | None]


class ModelVersionsResponse(BaseModel):
    restaurant_id: str
    latest_version: int = Field(ge=0)
    versions: list[ModelVersionMetadata]
