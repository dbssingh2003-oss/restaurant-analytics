
import os
from pathlib import Path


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

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(STORAGE_DIR / 'restaurant_analytics.db').as_posix()}",
)

# JWT authentication configuration.
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")

JWT_ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Dataset upload configuration.
MAX_UPLOAD_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
