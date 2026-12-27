"""Persist private personal data export jobs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261227_0007"
down_revision = "20261227_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "personal_data_exports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("bridge_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("download_hash", sa.String(64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_personal_exports_user_created", "personal_data_exports", ["user_id", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_personal_exports_user_created", table_name="personal_data_exports")
    op.drop_table("personal_data_exports")
