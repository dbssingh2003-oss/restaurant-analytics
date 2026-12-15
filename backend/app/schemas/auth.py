
import re

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


EMAIL_PATTERN = re.compile(
    r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
)


class RestaurantRegistrationRequest(BaseModel):
    restaurant_name: str = Field(
        min_length=2,
        max_length=150,
    )

    owner_email: str = Field(
        min_length=5,
        max_length=255,
    )

    password: str = Field(
        min_length=8,
        max_length=128,
    )

    @field_validator("restaurant_name")
    @classmethod
    def validate_restaurant_name(cls, value: str) -> str:
        value = value.strip()

        if len(value) < 2:
            raise ValueError(
                "Restaurant name must contain at least 2 characters."
            )

        return value

    @field_validator("owner_email")
    @classmethod
    def validate_owner_email(cls, value: str) -> str:
        value = value.strip().lower()

        if not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address.")

        return value


class RestaurantLoginRequest(BaseModel):
    owner_email: str = Field(
        min_length=5,
        max_length=255,
    )

    password: str = Field(
        min_length=1,
        max_length=128,
    )

    @field_validator("owner_email")
    @classmethod
    def normalize_owner_email(cls, value: str) -> str:
        return value.strip().lower()


class RestaurantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    restaurant_id: str
    restaurant_name: str
    owner_email: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    restaurant: RestaurantResponse
