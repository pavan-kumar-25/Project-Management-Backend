from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin


class NeoStatsUser(DocumentMixin, Base):
    __tablename__ = "neo_stats_users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(50), default="User")
    mci_admin: Mapped[bool] = mapped_column(Boolean, default=False)

    azure_ad_id: Mapped[str | None] = mapped_column(String(255))
    emp_id: Mapped[str | None] = mapped_column(String(255))
    manager: Mapped[str | None] = mapped_column(String(255))
    company: Mapped[str | None] = mapped_column(String(255))
    employment_type: Mapped[str | None] = mapped_column(String(255))
    designation: Mapped[str | None] = mapped_column(String(255))
    profile_pic: Mapped[str | None] = mapped_column(String(255))
    employment_status: Mapped[str | None] = mapped_column(String(255))
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deactivation_reason: Mapped[str | None] = mapped_column(String(255))

    line_manager_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("neo_stats_users.id", ondelete="SET NULL"), index=True
    )
    deactivated_by_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("neo_stats_users.id", ondelete="SET NULL")
    )
