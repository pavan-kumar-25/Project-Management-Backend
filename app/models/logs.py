from datetime import datetime

from sqlalchemy import DateTime, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin, project_fk, user_fk


class AuditLog(DocumentMixin, Base):
    __tablename__ = "audit_logs"

    field_changed: Mapped[str | None] = mapped_column(String(255))
    previous_value: Mapped[str | None] = mapped_column(String(255))
    new_value: Mapped[str | None] = mapped_column(String(255))
    time_stamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    project_id: Mapped[int | None] = project_fk()
    changed_by_id: Mapped[int | None] = user_fk()


class JobRunMixin:
    """Columns shared by the scheduled-job log tables."""

    job_status: Mapped[str | None] = mapped_column(String(255))
    trigger_source: Mapped[str | None] = mapped_column(String(255))
    error_message: Mapped[str | None] = mapped_column(Text)
    status_snapshot = mapped_column(JSONB)
    triggered_by_id: Mapped[int | None] = user_fk(index=False)


class EmailLogMixin(JobRunMixin):
    recipients = mapped_column(JSONB)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FridayReminderEmailLog(EmailLogMixin, DocumentMixin, Base):
    __tablename__ = "friday_reminder_email_logs"


class TimesheetUtilizationEmailLog(EmailLogMixin, DocumentMixin, Base):
    __tablename__ = "timesheet_utilization_email_logs"


class WeeklySummaryEmailLog(EmailLogMixin, DocumentMixin, Base):
    __tablename__ = "weekly_summary_email_logs"


class HrEmployeeSyncLog(JobRunMixin, DocumentMixin, Base):
    __tablename__ = "hr_employee_sync_logs"

    ran_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
