"""Field visibility and reversible discovery dismissals."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261231_0015"
down_revision = "20261231_0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "profile_privacy",
        sa.Column(
            "user_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("fields", postgresql.JSONB(), nullable=False),
    )
    op.create_table(
        "discovery_dismissals",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "user_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "member_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.UniqueConstraint("user_id", "member_id", name="uq_discovery_dismissal"),
    )


def downgrade() -> None:
    op.drop_table("discovery_dismissals")
    op.drop_table("profile_privacy")
