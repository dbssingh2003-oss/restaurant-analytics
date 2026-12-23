
from pydantic import BaseModel, Field


class BusinessRecommendation(BaseModel):
    title: str
    category: str
    priority: str
    description: str
    supporting_metric: str
    suggested_action: str


class BusinessRecommendationsResponse(BaseModel):
    dataset_id: str
    filename: str

    total_recommendations: int

    recommendations: list[BusinessRecommendation] = Field(
        default_factory=list
    )

    insights_summary: list[str] = Field(
        default_factory=list
    )

    limitations: list[str] = Field(
        default_factory=list
    )
