"""create neo_stats_users

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "neo_stats_users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.String(36), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("username", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column("role", sa.String(50), nullable=False),
        sa.Column("mci_admin", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_neo_stats_users_document_id", "neo_stats_users", ["document_id"], unique=True)
    op.create_index("ix_neo_stats_users_email", "neo_stats_users", ["email"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_neo_stats_users_email", table_name="neo_stats_users")
    op.drop_index("ix_neo_stats_users_document_id", table_name="neo_stats_users")
    op.drop_table("neo_stats_users")
