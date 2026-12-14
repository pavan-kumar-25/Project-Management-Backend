from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin, project_fk


class Phase(DocumentMixin, Base):
    __tablename__ = "phases"

    name: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)


class Milestone(DocumentMixin, Base):
    __tablename__ = "milestones"

    name: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    milestone_status: Mapped[str | None] = mapped_column(String(255))
    start_date: Mapped[date | None] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date)
    revised_date: Mapped[date | None] = mapped_column(Date)

    # Flattened `milestone.stats` components (scope / timeline / quality)
    scope_status: Mapped[str | None] = mapped_column(String(255))
    scope_comment: Mapped[str | None] = mapped_column(Text)
    timeline_status: Mapped[str | None] = mapped_column(String(255))
    timeline_comment: Mapped[str | None] = mapped_column(Text)
    quality_status: Mapped[str | None] = mapped_column(String(255))
    quality_comment: Mapped[str | None] = mapped_column(Text)

    project_id: Mapped[int | None] = project_fk()
    phase_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("phases.id", ondelete="SET NULL"), index=True
    )
