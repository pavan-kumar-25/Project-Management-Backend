from datetime import date

from sqlalchemy import Column, Date, ForeignKey, Integer, String, Table, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import DocumentMixin, project_fk, user_fk


class Project(DocumentMixin, Base):
    __tablename__ = "projects"

    name: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    client: Mapped[str | None] = mapped_column(String(255))
    project_type: Mapped[str | None] = mapped_column(String(255))
    technical_category: Mapped[str | None] = mapped_column(String(255))
    microsoft_category: Mapped[str | None] = mapped_column(String(255))
    region: Mapped[str | None] = mapped_column(String(255))
    country: Mapped[str | None] = mapped_column(String(255))
    lifecycle_status: Mapped[str] = mapped_column(String(255), nullable=False, default="Not Started")
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)

    # Documents
    sow: Mapped[str | None] = mapped_column(String(255))
    nda: Mapped[str | None] = mapped_column(String(255))
    project_plan: Mapped[str | None] = mapped_column(String(255))
    estimate: Mapped[str | None] = mapped_column(String(255))
    project_kick_off: Mapped[str | None] = mapped_column(String(255))
    brd_document: Mapped[str | None] = mapped_column(String(255))
    hld_document: Mapped[str | None] = mapped_column(String(255))
    mci_customer_consent: Mapped[str | None] = mapped_column(String(255))
    sharepoint_documents = mapped_column(JSONB)

    # Core team
    ae_id: Mapped[int | None] = user_fk()
    pm_id: Mapped[int | None] = user_fk()
    tl_id: Mapped[int | None] = user_fk()

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by_id: Mapped[int | None] = user_fk()


class ProjectTeamMember(Base):
    """Flattened `project.team-member-details` component."""

    __tablename__ = "project_team_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = project_fk(nullable=False)
    user_id: Mapped[int | None] = user_fk()
    capacity: Mapped[int | None] = mapped_column(Integer)
    allocation_start: Mapped[date | None] = mapped_column(Date)
    allocation_end: Mapped[date | None] = mapped_column(Date)
    position: Mapped[int] = mapped_column(Integer, default=0)


class ProjectMembership(DocumentMixin, Base):
    """Legacy membership rows; not used for access control."""

    __tablename__ = "project_memberships"

    role: Mapped[str | None] = mapped_column(String(255))
    project_id: Mapped[int | None] = project_fk()
    user_id: Mapped[int | None] = user_fk()


class ProjectMeta(DocumentMixin, Base):
    __tablename__ = "project_metas"

    technical_category = mapped_column(JSONB)
    microsoft_category = mapped_column(JSONB)
    region = mapped_column(JSONB)


project_meta_users = Table(
    "project_meta_users",
    Base.metadata,
    Column("project_meta_id", Integer, ForeignKey("project_metas.id", ondelete="CASCADE"), primary_key=True),
    Column("user_id", Integer, ForeignKey("neo_stats_users.id", ondelete="CASCADE"), primary_key=True),
)
