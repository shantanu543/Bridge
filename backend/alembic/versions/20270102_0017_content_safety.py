"""Content report evidence and individual comment moderation."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20270102_0017"
down_revision = "20261231_0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cohort_comments", sa.Column("hidden_at", sa.DateTime(timezone=True)))
    op.add_column(
        "member_reports",
        sa.Column("source_type", sa.String(32), nullable=False, server_default="PROFILE"),
    )
    op.add_column("member_reports", sa.Column("source_id", postgresql.UUID(as_uuid=True)))
    op.add_column("member_reports", sa.Column("evidence", postgresql.JSONB()))


def downgrade() -> None:
    for column in ("evidence", "source_id", "source_type"):
        op.drop_column("member_reports", column)
    op.drop_column("cohort_comments", "hidden_at")
