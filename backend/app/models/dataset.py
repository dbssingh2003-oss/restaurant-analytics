
import uuid

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

def generate_dataset_id() -> str:
    """Generate a unique dataset identifier."""

    return f"data_{uuid.uuid4().hex}"

class Dataset(Base):
    """Database model representing an uploaded restaurant dataset."""

    __tablename__ = "datasets"

    dataset_id: Mapped[str] = mapped_column(
        String(64),
        primary_key=True,
        default=generate_dataset_id,
    )

    restaurant_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("restaurants.restaurant_id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    stored_filename: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
    )

    row_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    column_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    file_size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"Dataset("
            f"dataset_id={self.dataset_id!r}, "
            f"restaurant_id={self.restaurant_id!r}, "
            f"original_filename={self.original_filename!r}"
            f")"
        )