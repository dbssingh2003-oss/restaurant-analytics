
import os

from datetime import datetime, timedelta, timezone

import jwt

from pwdlib import PasswordHash

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_ALGORITHM,
    JWT_SECRET_KEY,
)
from app.core.database import get_db
from app.models.restaurant import Restaurant


password_hasher = PasswordHash.recommended()

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Securely hash a password using Argon2."""

    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """Verify a password against its stored hash."""

    return password_hasher.verify(
        plain_password,
        hashed_password,
    )


def _get_jwt_secret() -> str:
    """Retrieve and validate the JWT signing secret."""

    secret = os.getenv(
        "JWT_SECRET_KEY",
        JWT_SECRET_KEY,
    )

    if not secret or len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY is missing or too short. "
            "Configure a secret containing at least 32 characters."
        )

    return secret


def create_access_token(subject: str) -> str:
    """Create a signed JWT access token."""

    if not subject:
        raise ValueError("Token subject cannot be empty.")

    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": subject,
        "iat": now,
        "exp": expires_at,
        "token_type": "access",
    }

    return jwt.encode(
        payload,
        _get_jwt_secret(),
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""

    payload = jwt.decode(
        token,
        _get_jwt_secret(),
        algorithms=[JWT_ALGORITHM],
    )

    if payload.get("token_type") != "access":
        raise jwt.InvalidTokenError(
            "Invalid token type."
        )

    if not payload.get("sub"):
        raise jwt.InvalidTokenError(
            "Token subject is missing."
        )

    return payload


def get_current_restaurant(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> Restaurant:
    """Identify the active restaurant using its JWT."""

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_access_token(
            credentials.credentials
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    restaurant_id = payload["sub"]

    restaurant = db.scalar(
        select(Restaurant).where(
            Restaurant.restaurant_id == restaurant_id,
            Restaurant.is_active.is_(True),
        )
    )

    if restaurant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Restaurant account is unavailable.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return restaurant
