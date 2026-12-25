
import pandas as pd

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    Response,
    status,
)
from fastapi.responses import FileResponse

from sqlalchemy.orm import Session

from app.core.config import MAX_UPLOAD_SIZE_BYTES
from app.core.database import get_db
from app.core.security import get_current_restaurant

from app.models.restaurant import Restaurant

from app.schemas.analytics import AnalyticsResponse
from app.schemas.dataset import (
    DatasetResponse,
    DatasetValidationResponse,
)

from app.schemas.prediction import RevenuePredictionResponse

from app.schemas.model_registry import (
    ModelVersionMetadata,
    ModelVersionsResponse,
)

from app.services.analytics_service import calculate_analytics
from app.services.dataset_validator import validate_dataset
from app.services.prediction_service import generate_revenue_forecast

from app.services.dataset_storage import (
    save_dataset,
    list_datasets,
    get_dataset,
    delete_dataset,
    get_dataset_file_path,
)

from app.services.model_registry import (
    get_latest_model_metadata,
    list_model_versions,
)

# Dataset Insights API
from app.api.dataset_insights_api import dataset_insights_router

# Business Recommendations API
from app.api.business_recommendations_api import (
    business_recommendations_router,
)


router = APIRouter()


# Register Dataset Insights routes
router.include_router(dataset_insights_router)

# Register Business Recommendations routes
router.include_router(business_recommendations_router)


def _read_csv_file(file: UploadFile) -> pd.DataFrame:
    """Check upload size and read a CSV file safely."""

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a CSV file.",
        )

    try:
        file.file.seek(0, 2)
        file_size = file.file.tell()
        file.file.seek(0)

        if file_size > MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=(
                    f"File size exceeds the maximum allowed "
                    f"limit of {MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB."
                ),
            )

        return pd.read_csv(file.file)

    except HTTPException:
        raise

    except pd.errors.EmptyDataError:
        raise HTTPException(
            status_code=400,
            detail="The uploaded CSV file is empty or has no header row.",
        )

    except (pd.errors.ParserError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file could not be parsed as a valid CSV.",
        )

    except OSError:
        raise HTTPException(
            status_code=400,
            detail="Unable to read the uploaded file.",
        )


def _validate_uploaded_dataframe(
    df: pd.DataFrame,
    filename: str,
) -> None:
    """Validate an uploaded DataFrame."""

    validation = validate_dataset(
        df=df,
        filename=filename,
    )

    if not validation.is_valid:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Dataset validation failed.",
                "errors": validation.errors,
                "missing_columns": validation.missing_columns,
            },
        )


# --------------------------------------------------
# HEALTH
# --------------------------------------------------

@router.get(
    "/health",
    tags=["Health"],
)
def health_check():
    return {
        "status": "healthy",
        "service": "restaurant-analytics-backend",
    }


# --------------------------------------------------
# DATASET VALIDATION
# --------------------------------------------------

@router.post(
    "/datasets/validate",
    response_model=DatasetValidationResponse,
    tags=["Datasets"],
)
def validate_uploaded_dataset(
    file: UploadFile = File(...),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Validate a CSV uploaded by an authenticated restaurant."""

    df = _read_csv_file(file)

    return validate_dataset(
        df=df,
        filename=file.filename,
    )


# --------------------------------------------------
# DATASET STORAGE
# --------------------------------------------------

@router.post(
    "/datasets/upload",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Datasets"],
)
def upload_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Validate and permanently store a restaurant's CSV dataset."""

    df = _read_csv_file(file)

    _validate_uploaded_dataframe(
        df=df,
        filename=file.filename,
    )

    try:
        file.file.seek(0)
        content = file.file.read()

        dataset = save_dataset(
            db=db,
            restaurant_id=current_restaurant.restaurant_id,
            original_filename=file.filename,
            content=content,
            row_count=len(df),
            column_count=len(df.columns),
        )

        return dataset

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to store the uploaded dataset.",
        )


@router.get(
    "/datasets",
    response_model=list[DatasetResponse],
    tags=["Datasets"],
)
def get_all_datasets(
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """List datasets belonging to the authenticated restaurant."""

    return list_datasets(
        db=db,
        restaurant_id=current_restaurant.restaurant_id,
    )


@router.get(
    "/datasets/{dataset_id}",
    response_model=DatasetResponse,
    tags=["Datasets"],
)
def get_dataset_details(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Get dataset metadata belonging to the authenticated restaurant."""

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

    return dataset


@router.get(
    "/datasets/{dataset_id}/download",
    response_class=FileResponse,
    tags=["Datasets"],
)
def download_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Download a CSV belonging to the authenticated restaurant."""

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

    return FileResponse(
        path=file_path,
        media_type="text/csv",
        filename=dataset.original_filename,
    )


@router.delete(
    "/datasets/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Datasets"],
)
def remove_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Delete a dataset belonging to the authenticated restaurant."""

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
        delete_dataset(
            db=db,
            dataset=dataset,
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Dataset record was deleted, but its file could not be removed.",
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------
# ANALYTICS
# --------------------------------------------------

@router.post(
    "/analytics",
    response_model=AnalyticsResponse,
    tags=["Analytics"],
)
def get_restaurant_analytics(
    file: UploadFile = File(...),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Calculate analytics for an authenticated restaurant's upload."""

    df = _read_csv_file(file)

    _validate_uploaded_dataframe(
        df=df,
        filename=file.filename,
    )

    try:
        return calculate_analytics(
            df=df,
            filename=file.filename,
        )

    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


# --------------------------------------------------
# REVENUE PREDICTION
# --------------------------------------------------

@router.post(
    "/predictions/revenue",
    response_model=RevenuePredictionResponse,
    tags=["Predictions"],
)
def predict_revenue(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    forecast_days: int = Query(
        default=7,
        ge=1,
        le=30,
        description="Number of future days to forecast.",
    ),
    retrain: bool = Query(
        default=True,
        description=(
            "Train and save a new model version when true; "
            "otherwise reuse the latest saved model."
        ),
    ),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Predict revenue for the authenticated restaurant."""

    df = _read_csv_file(file)

    _validate_uploaded_dataframe(
        df=df,
        filename=file.filename,
    )

    try:
        return generate_revenue_forecast(
            df=df,
            filename=file.filename,
            restaurant_id=current_restaurant.restaurant_id,
            forecast_days=forecast_days,
            retrain=retrain,
            db=db,
        )

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


# --------------------------------------------------
# MODEL REGISTRY
# --------------------------------------------------

@router.get(
    "/models/versions",
    response_model=ModelVersionsResponse,
    tags=["Models"],
)
def get_restaurant_model_versions(
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """List model versions for the authenticated restaurant."""

    try:
        versions = list_model_versions(
            current_restaurant.restaurant_id,
            db=db,
        )

        latest_version = max(
            (item["version"] for item in versions),
            default=0,
        )

        return ModelVersionsResponse(
            restaurant_id=current_restaurant.restaurant_id,
            latest_version=latest_version,
            versions=versions,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.get(
    "/models/latest",
    response_model=ModelVersionMetadata | None,
    tags=["Models"],
)
def get_restaurant_latest_model(
    db: Session = Depends(get_db),
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Get the latest model metadata for the authenticated restaurant."""

    try:
        return get_latest_model_metadata(
            current_restaurant.restaurant_id,
            db=db,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )
