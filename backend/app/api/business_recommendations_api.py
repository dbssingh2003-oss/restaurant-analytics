
import pandas as pd

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_restaurant

from app.models.restaurant import Restaurant

from app.schemas.business_recommendations import (
    BusinessRecommendationsResponse,
)

from app.services.dataset_storage import (
    get_dataset,
    get_dataset_file_path,
)

from app.services.business_recommendations_service import (
    calculate_business_recommendations,
)


business_recommendations_router = APIRouter()


@business_recommendations_router.get(
    "/datasets/{dataset_id}/recommendations",
    response_model=BusinessRecommendationsResponse,
    tags=["Datasets"],
)
def get_business_recommendations(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(get_current_restaurant),
):
    # Retrieve only the dataset belonging to the authenticated restaurant.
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

    # Locate the stored CSV file.
    try:
        file_path = get_dataset_file_path(dataset)

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found.",
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to access the dataset file.",
        )

    # Read the CSV and generate business recommendations.
    try:
        df = pd.read_csv(file_path)

        recommendations = calculate_business_recommendations(
            df=df,
            dataset_id=dataset.dataset_id,
            filename=dataset.original_filename,
        )

    except (
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
        UnicodeDecodeError,
        ValueError,
        TypeError,
    ):
        raise HTTPException(
            status_code=500,
            detail="Unable to generate business recommendations from this dataset.",
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to read the dataset file.",
        )

    return recommendations
