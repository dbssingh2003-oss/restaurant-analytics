
import pandas as pd

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_restaurant

from app.models.restaurant import Restaurant

from app.schemas.dataset_insights import (
    DatasetDateRange,
    DatasetDataQuality,
    DatasetInsightsResponse,
    DatasetOverview,
    DatasetRevenueMetrics,
)

from app.services.dataset_storage import (
    get_dataset,
    get_dataset_file_path,
)

from app.services.dataset_insights_service import (
    calculate_dataset_insights,
)


dataset_insights_router = APIRouter()


@dataset_insights_router.get(
    "/datasets/{dataset_id}/insights",
    response_model=DatasetInsightsResponse,
    tags=["Datasets"],
)
def get_dataset_insights(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Calculate insights for a stored restaurant dataset."""

    dataset = get_dataset(
        db=db,
        dataset_id=dataset_id,
        restaurant_id=current_restaurant.restaurant_id,
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    try:
        file_path = get_dataset_file_path(dataset)

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Stored dataset file not found.",
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to access the stored dataset.",
        )

    try:
        df = pd.read_csv(file_path)

        insights = calculate_dataset_insights(df)

    except (
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
        UnicodeDecodeError,
        ValueError,
        TypeError,
    ):
        raise HTTPException(
            status_code=500,
            detail="Unable to calculate insights for the stored dataset.",
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to read the stored dataset.",
        )

    return DatasetInsightsResponse(
        overview=DatasetOverview(
            dataset_id=dataset.dataset_id,
            filename=dataset.original_filename,
            row_count=dataset.row_count,
            column_count=dataset.column_count,
            file_size_bytes=dataset.file_size_bytes,
        ),
        date_range=DatasetDateRange(
            **insights["date_range"],
        ),
        revenue=DatasetRevenueMetrics(
            **insights["revenue"],
        ),
        data_quality=DatasetDataQuality(
            **insights["data_quality"],
        ),
    )
