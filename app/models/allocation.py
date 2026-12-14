from datetime import date, datetime

from sqlalchemy import Date, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin, project_fk, user_fk


class AllocationClaim(DocumentMixin, Base):
    __tablename__ = "allocation_claims"

    request_type: Mapped[str | None] = mapped_column(String(255))
    claim_status: Mapped[str | None] = mapped_column(String(255))
    message: Mapped[str | None] = mapped_column(Text)
    pm_notes: Mapped[str | None] = mapped_column(Text)
    current_capacity: Mapped[int | None] = mapped_column(Integer)
    requested_capacity: Mapped[int | None] = mapped_column(Integer)
    approved_capacity: Mapped[int | None] = mapped_column(Integer)
    current_allocation_start: Mapped[date | None] = mapped_column(Date)
    current_allocation_end: Mapped[date | None] = mapped_column(Date)
    requested_allocation_start: Mapped[date | None] = mapped_column(Date)
    requested_allocation_end: Mapped[date | None] = mapped_column(Date)
    approved_allocation_start: Mapped[date | None] = mapped_column(Date)
    approved_allocation_end: Mapped[date | None] = mapped_column(Date)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    project_id: Mapped[int | None] = project_fk()
    requester_id: Mapped[int | None] = user_fk()
    reviewed_by_id: Mapped[int | None] = user_fk(index=False)


class TeamAllocationLog(DocumentMixin, Base):
    __tablename__ = "team_allocation_logs"

    capacity: Mapped[int | None] = mapped_column(Integer)
    allocation_start: Mapped[date | None] = mapped_column(Date)
    allocation_end: Mapped[date | None] = mapped_column(Date)
    previous_capacity: Mapped[int | None] = mapped_column(Integer)
    previous_allocation_start: Mapped[date | None] = mapped_column(Date)
    previous_allocation_end: Mapped[date | None] = mapped_column(Date)
    change_type: Mapped[str | None] = mapped_column(String(255))
    change_source: Mapped[str | None] = mapped_column(String(255))
    recorded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    project_id: Mapped[int | None] = project_fk()
    user_id: Mapped[int | None] = user_fk()
    changed_by_id: Mapped[int | None] = user_fk(index=False)
