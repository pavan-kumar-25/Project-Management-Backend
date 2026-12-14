from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin, project_fk, user_fk


class Timesheet(DocumentMixin, Base):
    __tablename__ = "timesheets"

    timesheet_id: Mapped[str | None] = mapped_column(String(255))
    week_start_date: Mapped[date | None] = mapped_column(Date, index=True)
    week_end_date: Mapped[date | None] = mapped_column(Date)
    timesheet_status: Mapped[str | None] = mapped_column(String(255))
    total_hours: Mapped[int | None] = mapped_column(Integer)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comments: Mapped[str | None] = mapped_column(Text)

    # Flattened `timesheet.leave-by-day` component
    leave_monday: Mapped[str | None] = mapped_column(String(255))
    leave_tuesday: Mapped[str | None] = mapped_column(String(255))
    leave_wednesday: Mapped[str | None] = mapped_column(String(255))
    leave_thursday: Mapped[str | None] = mapped_column(String(255))
    leave_friday: Mapped[str | None] = mapped_column(String(255))
    leave_saturday: Mapped[str | None] = mapped_column(String(255))
    leave_sunday: Mapped[str | None] = mapped_column(String(255))

    user_id: Mapped[int | None] = user_fk()
    approved_by_id: Mapped[int | None] = user_fk(index=False)


class TimesheetEntry(DocumentMixin, Base):
    __tablename__ = "timesheet_entries"

    timesheet_entries_id: Mapped[str | None] = mapped_column(String(255))
    date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    description: Mapped[str | None] = mapped_column(Text)

    # Flattened `timesheet.weekly-hours` component
    hours_monday: Mapped[int | None] = mapped_column(Integer)
    hours_tuesday: Mapped[int | None] = mapped_column(Integer)
    hours_wednesday: Mapped[int | None] = mapped_column(Integer)
    hours_thursday: Mapped[int | None] = mapped_column(Integer)
    hours_friday: Mapped[int | None] = mapped_column(Integer)
    hours_saturday: Mapped[int | None] = mapped_column(Integer)
    hours_sunday: Mapped[int | None] = mapped_column(Integer)

    timesheet_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("timesheets.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[int | None] = project_fk(ondelete="SET NULL")
