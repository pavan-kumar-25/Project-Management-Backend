"""Slim projects schema: lifecycle_status, version, created_by_id; drop unused columns.

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-08
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("lifecycle_status", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "projects",
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column("projects", sa.Column("created_by_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_projects_created_by_id"), "projects", ["created_by_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_projects_created_by_id_neo_stats_users"),
        "projects",
        "neo_stats_users",
        ["created_by_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # Backfill lifecycle from schedule_status; empty/null -> Not Started.
    op.execute(
        """
        UPDATE projects
        SET lifecycle_status = CASE
            WHEN schedule_status IS NULL OR btrim(schedule_status) = '' THEN 'Not Started'
            WHEN lower(schedule_status) LIKE '%cancel%' THEN 'Cancelled'
            WHEN lower(schedule_status) LIKE '%complete%'
              OR lower(schedule_status) LIKE '%done%'
              OR lower(schedule_status) LIKE '%closed%'
              OR lower(schedule_status) LIKE '%delivered%' THEN 'Completed'
            WHEN lower(schedule_status) LIKE '%delay%'
              OR lower(schedule_status) LIKE '%blocked%'
              OR lower(schedule_status) LIKE '%overdue%' THEN 'Delayed'
            WHEN lower(schedule_status) LIKE '%hold%' THEN 'On Hold'
            WHEN lower(schedule_status) LIKE '%progress%'
              OR lower(schedule_status) LIKE '%active%'
              OR lower(schedule_status) LIKE '%ongoing%'
              OR lower(schedule_status) LIKE '%on track%' THEN 'In Progress'
            WHEN lower(schedule_status) LIKE '%not started%'
              OR lower(schedule_status) LIKE '%planned%'
              OR lower(schedule_status) LIKE '%pending%'
              OR lower(schedule_status) LIKE '%draft%'
              OR lower(schedule_status) LIKE '%not applicable%' THEN 'Not Started'
            ELSE 'Not Started'
        END
        """
    )
    op.alter_column(
        "projects",
        "lifecycle_status",
        existing_type=sa.String(length=255),
        nullable=False,
        server_default="Not Started",
    )

    op.create_check_constraint(
        "ck_projects_end_date_gte_start_date",
        "projects",
        "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
    )

    for col in (
        "project_code",
        "project_category",
        "priority",
        "partnership",
        "department",
        "tp_id",
        "schedule_status",
        "status_timeline",
        "status_scope",
        "status_quality",
        "status_overall",
        "comment_timeline",
        "comment_scope",
        "comment_quality",
        "comment_overall",
    ):
        op.drop_column("projects", col)
    op.drop_column("projects", "tags")

    # Roster cleanup before unique index.
    op.execute("DELETE FROM project_team_members WHERE user_id IS NULL")
    op.execute(
        """
        DELETE FROM project_team_members a
        USING project_team_members b
        WHERE a.project_id = b.project_id
          AND a.user_id = b.user_id
          AND a.id > b.id
        """
    )
    op.create_index(
        "uq_project_team_members_project_user",
        "project_team_members",
        ["project_id", "user_id"],
        unique=True,
    )

    op.alter_column(
        "audit_logs",
        "previous_value",
        existing_type=sa.String(length=255),
        type_=sa.Text(),
        existing_nullable=True,
    )
    op.alter_column(
        "audit_logs",
        "new_value",
        existing_type=sa.String(length=255),
        type_=sa.Text(),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "audit_logs",
        "new_value",
        existing_type=sa.Text(),
        type_=sa.String(length=255),
        existing_nullable=True,
    )
    op.alter_column(
        "audit_logs",
        "previous_value",
        existing_type=sa.Text(),
        type_=sa.String(length=255),
        existing_nullable=True,
    )

    op.drop_index("uq_project_team_members_project_user", table_name="project_team_members")

    op.add_column("projects", sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    for col in (
        "comment_overall",
        "comment_quality",
        "comment_scope",
        "comment_timeline",
        "status_overall",
        "status_quality",
        "status_scope",
        "status_timeline",
        "schedule_status",
        "tp_id",
        "department",
        "partnership",
        "priority",
        "project_category",
        "project_code",
    ):
        op.add_column("projects", sa.Column(col, sa.String(length=255), nullable=True))

    op.execute(
        """
        UPDATE projects
        SET schedule_status = lifecycle_status
        WHERE lifecycle_status IS NOT NULL
        """
    )

    op.drop_constraint("ck_projects_end_date_gte_start_date", "projects", type_="check")
    op.drop_constraint(op.f("fk_projects_created_by_id_neo_stats_users"), "projects", type_="foreignkey")
    op.drop_index(op.f("ix_projects_created_by_id"), table_name="projects")
    op.drop_column("projects", "created_by_id")
    op.drop_column("projects", "version")
    op.drop_column("projects", "lifecycle_status")
