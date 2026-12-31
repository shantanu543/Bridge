"""Notification preferences and session-bound push devices."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261231_0014"
down_revision = "20261231_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "notification_preferences",
        sa.Column(
            "user_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), primary_key=True
        ),
        *[
            sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.true())
            for name in ("push_enabled", "messages", "connections", "groups", "referrals")
        ],
        sa.Column("quiet_start", sa.Integer()),
        sa.Column("quiet_end", sa.Integer()),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="UTC"),
    )
    op.create_table(
        "push_devices",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "session_id",
            uuid,
            sa.ForeignKey("user_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token", sa.Text(), nullable=False, unique=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_table(
        "push_deliveries",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "notification_id",
            uuid,
            sa.ForeignKey("bridge_notifications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "device_id", uuid, sa.ForeignKey("push_devices.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("retry_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("notification_id", "device_id", name="uq_push_delivery"),
    )


def downgrade() -> None:
    op.drop_table("push_deliveries")
    op.drop_table("push_devices")
    op.drop_table("notification_preferences")
