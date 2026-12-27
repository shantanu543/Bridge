"""Add Cohort comments and reactions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261227_0010"
down_revision = "20261227_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "cohort_comments",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "post_id", uuid, sa.ForeignKey("cohort_posts.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "author_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_cohort_comments_post", "cohort_comments", ["post_id", "created_at"])
    op.create_table(
        "cohort_reactions",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "post_id", uuid, sa.ForeignKey("cohort_posts.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "user_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.UniqueConstraint("post_id", "user_id", name="uq_cohort_reaction"),
    )


def downgrade() -> None:
    op.drop_table("cohort_reactions")
    op.drop_index("ix_cohort_comments_post", table_name="cohort_comments")
    op.drop_table("cohort_comments")
