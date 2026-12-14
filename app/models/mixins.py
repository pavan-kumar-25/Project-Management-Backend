import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column


class DocumentMixin:
    """Common columns: integer id, frontend-facing document_id, timestamps."""

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(36), unique=True, index=True, default=lambda: str(uuid.uuid4())
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


def user_fk(nullable: bool = True, index: bool = True) -> Mapped[int | None]:
    """Nullable-by-default FK to neo_stats_users (SET NULL when the user is removed)."""
    return mapped_column(
        Integer,
        ForeignKey("neo_stats_users.id", ondelete="SET NULL"),
        nullable=nullable,
        index=index,
    )


def project_fk(nullable: bool = True, ondelete: str = "CASCADE") -> Mapped[int | None]:
    return mapped_column(
        Integer, ForeignKey("projects.id", ondelete=ondelete), nullable=nullable, index=True
    )
