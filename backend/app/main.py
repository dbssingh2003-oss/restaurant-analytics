

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import router
from app.api.auth_router import router as authentication_router

from app.core.config import (
    APP_NAME,
    APP_VERSION,
    APP_DESCRIPTION,
    API_V1_PREFIX,
)

from app.core.database import create_db_tables


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables when the application starts."""

    create_db_tables()
    yield


app = FastAPI(
    title=APP_NAME,
    description=APP_DESCRIPTION,
    version=APP_VERSION,
    lifespan=lifespan,
)

# Configure allowed frontend origins.
cors_origins_value = os.getenv(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)

allowed_origins = [
    origin.strip().rstrip("/")
    for origin in cors_origins_value.split(",")
    if origin.strip()
]

if not allowed_origins:
    raise RuntimeError(
        "CORS_ALLOWED_ORIGINS must contain at least one allowed origin."
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# Existing application APIs.
app.include_router(
    router,
    prefix=API_V1_PREFIX,
)

# Authentication APIs.
app.include_router(
    authentication_router,
    prefix=API_V1_PREFIX,
)


@app.get("/")
def home():
    return {
        "message": "Welcome to the Restaurant Intelligence Platform API",
        "status": "running",
    }
