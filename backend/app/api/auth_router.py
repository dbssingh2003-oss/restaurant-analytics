
from fastapi import APIRouter, Depends, HTTPException, status

from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_restaurant,
)
from app.models.restaurant import Restaurant

from app.schemas.auth import (
    RestaurantRegistrationRequest,
    RestaurantLoginRequest,
    RestaurantResponse,
    TokenResponse,
)

from app.services.auth_service import (
    register_restaurant,
    authenticate_restaurant,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RestaurantRegistrationRequest,
    db: Session = Depends(get_db),
):
    """Register a restaurant and issue its access token."""

    try:
        restaurant = register_restaurant(
            db=db,
            restaurant_name=request.restaurant_name,
            owner_email=request.owner_email,
            password=request.password,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    access_token = create_access_token(
        restaurant.restaurant_id
    )

    return TokenResponse(
        access_token=access_token,
        restaurant=RestaurantResponse.model_validate(
            restaurant
        ),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
)
def login(
    request: RestaurantLoginRequest,
    db: Session = Depends(get_db),
):
    """Authenticate a restaurant and issue an access token."""

    restaurant = authenticate_restaurant(
        db=db,
        owner_email=request.owner_email,
        password=request.password,
    )

    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(
        restaurant.restaurant_id
    )

    return TokenResponse(
        access_token=access_token,
        restaurant=RestaurantResponse.model_validate(
            restaurant
        ),
    )


@router.get(
    "/me",
    response_model=RestaurantResponse,
)
def get_my_restaurant(
    current_restaurant: Restaurant = Depends(
        get_current_restaurant
    ),
):
    """Return the currently authenticated restaurant."""

    return current_restaurant
