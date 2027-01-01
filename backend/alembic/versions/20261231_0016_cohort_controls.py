"""Cohort join policies and moderation audit records."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261231_0016"
down_revision = "20261231_0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "cohorts", sa.Column("join_policy", sa.String(16), nullable=False, server_default="OPEN")
    )
    op.add_column("cohort_posts", sa.Column("hidden_at", sa.DateTime(timezone=True)))
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "cohort_moderation_actions",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "cohort_id", uuid, sa.ForeignKey("cohorts.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "actor_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("target_id", uuid, nullable=False),
        sa.Column("reason", sa.String(2000), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )


def downgrade() -> None:
    op.drop_table("cohort_moderation_actions")
    op.drop_column("cohort_posts", "hidden_at")
    op.drop_column("cohorts", "join_policy")
