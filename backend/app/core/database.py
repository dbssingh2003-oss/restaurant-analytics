from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import DATABASE_URL, STORAGE_DIR


# Ensure the local storage directory exists.
STORAGE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# SQLite requires this setting for FastAPI's threaded request handling.
connect_args = {}

if DATABASE_URL.startswith("sqlite"):
    connect_args["check_same_thread"] = False


# Create the database engine.
engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)


# Create the database session factory.
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


# Base class for all database models.
class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    """Provide a database session to API requests."""

    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


def create_db_tables() -> None:
    """Import all database models and create missing tables."""

    import app.models.restaurant  # noqa: F401
    import app.models.dataset  # noqa: F401
    import app.models.model_version  # noqa: F401

    Base.metadata.create_all(
        bind=engine
    )