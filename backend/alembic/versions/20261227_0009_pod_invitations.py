"""Add private Pod invitations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261227_0009"
down_revision = "20261227_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pod_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "pod_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("pods.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "invitee_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("bridge_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("pod_id", "invitee_id", name="uq_pod_invitee"),
    )


def downgrade() -> None:
    op.drop_table("pod_invitations")
