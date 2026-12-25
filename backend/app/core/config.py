import os
from pathlib import Path

from dotenv import load_dotenv


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

APP_NAME = "Restaurant Intelligence Platform"

APP_VERSION = "0.1.0"

APP_DESCRIPTION = (
    "API for restaurant analytics, revenue forecasting, "
    "and optimization."
)

API_V1_PREFIX = "/api/v1"

BASE_DIR = Path(__file__).resolve().parents[2]

STORAGE_DIR = BASE_DIR / "storage"

MODEL_STORAGE_DIR = STORAGE_DIR / "models"


# Load backend environment variables.
# Existing system environment variables take priority.
load_dotenv(BASE_DIR / ".env", override=False)


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

DATABASE_BACKEND = os.getenv(
    "DATABASE_BACKEND",
    "sqlite",
).strip().lower()

if DATABASE_BACKEND not in {"sqlite", "postgres"}:
    raise RuntimeError(
        "DATABASE_BACKEND must be either 'sqlite' or 'postgres'."
    )


if DATABASE_BACKEND == "postgres":

    configured_database_url = os.getenv(
        "DATABASE_URL",
        "",
    ).strip()

    if not configured_database_url:
        raise RuntimeError(
            "DATABASE_URL is required when "
            "DATABASE_BACKEND=postgres."
        )

    if configured_database_url.startswith("postgresql://"):
        DATABASE_URL = configured_database_url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )

    elif configured_database_url.startswith(
        "postgresql+psycopg://"
    ):
        DATABASE_URL = configured_database_url

    else:
        raise RuntimeError(
            "DATABASE_URL must use PostgreSQL with the psycopg driver."
        )

else:
    DATABASE_URL = (
        f"sqlite:///{(STORAGE_DIR / 'restaurant_analytics.db').as_posix()}"
    )


# --------------------------------------------------
# STORAGE CONFIGURATION
# --------------------------------------------------

STORAGE_BACKEND = os.getenv(
    "STORAGE_BACKEND",
    "local",
).strip().lower()

if STORAGE_BACKEND not in {"local", "supabase"}:
    raise RuntimeError(
        "STORAGE_BACKEND must be either 'local' or 'supabase'."
    )


SUPABASE_URL = os.getenv(
    "SUPABASE_URL",
    "",
).strip()

SUPABASE_SECRET_KEY = os.getenv(
    "SUPABASE_SECRET_KEY",
    "",
).strip()

SUPABASE_STORAGE_BUCKET = os.getenv(
    "SUPABASE_STORAGE_BUCKET",
    "restoiq-private",
).strip()


# --------------------------------------------------
# JWT AUTHENTICATION
# --------------------------------------------------

JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY",
    "",
)

JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 30


# --------------------------------------------------
# DATASET UPLOAD CONFIGURATION
# --------------------------------------------------

MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
