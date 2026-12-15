
from pydantic import BaseModel, Field


class ModelMetrics(BaseModel):
    mae: float = Field(ge=0)
    rmse: float = Field(ge=0)
    r2: float | None = None


class RevenueForecastPoint(BaseModel):
    forecast_date: str
    predicted_revenue: float = Field(ge=0)


class RevenuePredictionResponse(BaseModel):
    filename: str
    restaurant_id: str
    selected_model: str
    model_version: int
    model_reused: bool

    historical_days: int
    training_samples: int
    forecast_days: int

    model_metrics: dict[str, ModelMetrics]
    forecast: list[RevenueForecastPoint]

    notes: list[str] = Field(default_factory=list)
