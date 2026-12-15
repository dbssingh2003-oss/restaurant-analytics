
from contextlib import asynccontextmanager

from fastapi import FastAPI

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
