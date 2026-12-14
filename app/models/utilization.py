from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin, user_fk


class SnapshotMixin:
    overall_hours: Mapped[float | None] = mapped_column(Float)
    billable_hours: Mapped[float | None] = mapped_column(Float)
    applicable_hours: Mapped[float | None] = mapped_column(Float)
    overall_utilization: Mapped[float | None] = mapped_column(Float)
    billable_utilization: Mapped[float | None] = mapped_column(Float)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source: Mapped[str | None] = mapped_column(String(255))
    user_id: Mapped[int | None] = user_fk()


class TimesheetUtilizationWeeklySnapshot(SnapshotMixin, DocumentMixin, Base):
    __tablename__ = "timesheet_utilization_weekly_snapshots"

    week_start_date: Mapped[date | None] = mapped_column(Date)
    week_end_date: Mapped[date | None] = mapped_column(Date)
    attribution_month: Mapped[str | None] = mapped_column(String(255))
    has_submitted_timesheet: Mapped[bool | None] = mapped_column(Boolean)


class TimesheetUtilizationMonthlySnapshot(SnapshotMixin, DocumentMixin, Base):
    __tablename__ = "timesheet_utilization_monthly_snapshots"

    month: Mapped[str | None] = mapped_column(String(255))
    week_count: Mapped[int | None] = mapped_column(Integer)
