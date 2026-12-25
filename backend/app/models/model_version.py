from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ModelVersion(Base):
    """Database record for a restaurant-specific ML model version."""

    __tablename__ = "model_versions"

    __table_args__ = (
        UniqueConstraint(
            "restaurant_id",
            "version",
            name="uq_model_version_restaurant_version",
        ),
        Index(
            "ix_model_versions_restaurant_id",
            "restaurant_id",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    restaurant_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "restaurants.restaurant_id",
            ondelete="CASCADE",
        ),
        nullable=False,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    model_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    artifact: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    historical_days: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    training_samples: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    metrics: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"ModelVersion("
            f"restaurant_id={self.restaurant_id!r}, "
            f"version={self.version}, "
            f"model_name={self.model_name!r}"
            f")"
        )