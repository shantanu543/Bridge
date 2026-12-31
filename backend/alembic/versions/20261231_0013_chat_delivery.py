"""Persist read cursors and private chat attachments."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261231_0013"
down_revision = "20261227_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "chat_read_states",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "conversation_id",
            uuid,
            sa.ForeignKey("direct_conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("read_through", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conversation_id", "user_id", name="uq_chat_read_member"),
    )
    op.create_table(
        "chat_attachments",
        sa.Column("id", uuid, primary_key=True),
        sa.Column(
            "conversation_id",
            uuid,
            sa.ForeignKey("direct_conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "owner_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("content_type", sa.String(80), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.add_column(
        "direct_messages",
        sa.Column(
            "attachment_id",
            uuid,
            sa.ForeignKey("chat_attachments.id", ondelete="SET NULL"),
            unique=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("direct_messages", "attachment_id")
    op.drop_table("chat_attachments")
    op.drop_table("chat_read_states")
