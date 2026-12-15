
import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models.restaurant import Restaurant


EMAIL_PATTERN = re.compile(
    r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
)


def register_restaurant(
    db: Session,
    restaurant_name: str,
    owner_email: str,
    password: str,
) -> Restaurant:
    """Register a new restaurant account."""

    restaurant_name = restaurant_name.strip()
    owner_email = owner_email.strip().lower()

    if len(restaurant_name) < 2:
        raise ValueError("Invalid restaurant name.")

    if not EMAIL_PATTERN.fullmatch(owner_email):
        raise ValueError("Invalid email address.")

    if not 8 <= len(password) <= 128:
        raise ValueError(
            "Password must contain between 8 and 128 characters."
        )

    existing_restaurant = db.scalar(
        select(Restaurant).where(
            Restaurant.owner_email == owner_email
        )
    )

    if existing_restaurant is not None:
        raise ValueError(
            "An account with this email already exists."
        )

    restaurant = Restaurant(
        restaurant_name=restaurant_name,
        owner_email=owner_email,
        password_hash=hash_password(password),
    )

    db.add(restaurant)

    try:
        db.commit()
        db.refresh(restaurant)

    except IntegrityError as exc:
        db.rollback()

        raise ValueError(
            "An account with this email already exists."
        ) from exc

    return restaurant


def authenticate_restaurant(
    db: Session,
    owner_email: str,
    password: str,
) -> Restaurant | None:
    """Authenticate a restaurant using email and password."""

    owner_email = owner_email.strip().lower()

    restaurant = db.scalar(
        select(Restaurant).where(
            Restaurant.owner_email == owner_email
        )
    )

    if restaurant is None:
        return None

    if not restaurant.is_active:
        return None

    if not verify_password(
        password,
        restaurant.password_hash,
    ):
        return None

    return restaurant
