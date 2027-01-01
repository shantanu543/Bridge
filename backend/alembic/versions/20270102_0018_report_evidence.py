"""Deduplicated active reports and private attachment evidence."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20270102_0018"
down_revision = "20270102_0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE member_reports SET source_id = reported_id WHERE source_type = 'PROFILE' AND source_id IS NULL"
    )
    op.execute("""WITH ranked AS (SELECT id, row_number() OVER (
        PARTITION BY reporter_id, source_type, source_id ORDER BY CASE WHEN status = 'ESCALATED' THEN 0 ELSE 1 END, created_at, id) AS n
        FROM member_reports WHERE status IN ('OPEN', 'ESCALATED') AND source_id IS NOT NULL)
        UPDATE member_reports SET status = 'DUPLICATE' FROM ranked
        WHERE member_reports.id = ranked.id AND ranked.n > 1""")
    op.create_index(
        "uq_active_content_report",
        "member_reports",
        ["reporter_id", "source_type", "source_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('OPEN', 'ESCALATED') AND source_id IS NOT NULL"),
    )
    uuid = postgresql.UUID(as_uuid=True)
    op.create_table(
        "report_attachment_evidence",
        sa.Column(
            "report_id",
            uuid,
            sa.ForeignKey("member_reports.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("content_type", sa.String(80), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )
    op.create_table(
        "report_evidence_access",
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
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.execute("""INSERT INTO report_attachment_evidence (report_id, name, content_type, data)
        SELECT r.id, a.name, a.content_type, a.data FROM member_reports r
        JOIN direct_messages m ON r.source_type = 'DIRECT_MESSAGE' AND m.id = r.source_id AND m.sender_id = r.reported_id
        JOIN direct_conversations c ON c.id = m.conversation_id
        JOIN chat_attachments a ON a.id = m.attachment_id
        WHERE r.reporter_id IN (c.member_low_id, c.member_high_id) AND octet_length(a.data) <= 2097152""")
    op.create_index("ix_reports_queue", "member_reports", ["status", "created_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_reports_queue", table_name="member_reports")
    op.drop_table("report_evidence_access")
    op.drop_table("report_attachment_evidence")
    op.drop_index("uq_active_content_report", table_name="member_reports")
