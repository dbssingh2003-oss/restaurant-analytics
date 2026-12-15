
import uuid

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def generate_restaurant_id() -> str:
    """Generate a unique restaurant identifier."""

    return f"rest_{uuid.uuid4().hex[:12]}"


class Restaurant(Base):
    """Database model representing an individual restaurant."""

    __tablename__ = "restaurants"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    restaurant_id: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
        default=generate_restaurant_id,
    )

    restaurant_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    owner_email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"Restaurant("
            f"restaurant_id={self.restaurant_id!r}, "
            f"restaurant_name={self.restaurant_name!r}"
            f")"
        )
