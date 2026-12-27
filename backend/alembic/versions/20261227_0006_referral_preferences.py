"""Add recipient referral preferences."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261227_0006"
down_revision = "20261106_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "referral_preferences",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("bridge_users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("accepts_requests", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "monthly_cap",
            sa.Integer(),
            sa.CheckConstraint("monthly_cap >= 1 AND monthly_cap <= 100"),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_table("referral_preferences")
