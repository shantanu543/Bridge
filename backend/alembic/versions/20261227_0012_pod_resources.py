"""Add private Pod resources."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261227_0012"
down_revision = "20261227_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "pod_resources",
        sa.Column("id", uuid, primary_key=True),
        sa.Column("pod_id", uuid, sa.ForeignKey("pods.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "author_id", uuid, sa.ForeignKey("bridge_users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("url", sa.String(2048), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_pod_resources_pod", "pod_resources", ["pod_id"])


def downgrade() -> None:
    op.drop_index("ix_pod_resources_pod", table_name="pod_resources")
    op.drop_table("pod_resources")
