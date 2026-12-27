"""Add reviewer grants and moderation decision records."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261227_0011"
down_revision = "20261227_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "moderation_reviewers",
        sa.Column(
            "user_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), primary_key=True
        ),
    )
    op.create_table(
        "moderation_decisions",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "report_id",
            uuid,
            sa.ForeignKey("member_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "reviewer_id",
            uuid,
            sa.ForeignKey("bridge_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("outcome", sa.String(24), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_moderation_decisions_report", "moderation_decisions", ["report_id"])


def downgrade() -> None:
    op.drop_index("ix_moderation_decisions_report", table_name="moderation_decisions")
    op.drop_table("moderation_decisions")
    op.drop_table("moderation_reviewers")
