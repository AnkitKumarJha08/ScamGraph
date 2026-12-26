
from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Text,
    DateTime,
    ForeignKey
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


class ScamReport(Base):

    __tablename__ = "scam_reports"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    entity_type: Mapped[str] = mapped_column(
        String(20),
        index=True,
        nullable=False
    )

    entity_value: Mapped[str] = mapped_column(
        String(500),
        index=True,
        nullable=False
    )

    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        index=True
    )

    reporter_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    reporter = relationship(
        "User",
        back_populates="reports"
    )
