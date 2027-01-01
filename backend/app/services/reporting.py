"""Atomic report deduplication and attachment snapshots."""

from uuid import UUID, uuid4

from app.models import ChatAttachment, MemberReport, ReportAttachmentEvidence
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession


async def submit_report(
    session: AsyncSession,
    reporter: UUID,
    author: UUID,
    source_type: str,
    source_id: UUID,
    reason: str,
    details: str | None,
    evidence: dict | None = None,
    attachment: ChatAttachment | None = None,
) -> tuple[MemberReport, bool]:
    for _ in range(2):
        report_id = await session.scalar(
            insert(MemberReport)
            .values(
                id=uuid4(),
                reporter_id=reporter,
                reported_id=author,
                source_type=source_type,
                source_id=source_id,
                reason=reason,
                details=details,
                evidence=evidence,
                status="OPEN",
            )
            .on_conflict_do_nothing()
            .returning(MemberReport.id)
        )
        if report_id:
            if attachment is not None:
                session.add(
                    ReportAttachmentEvidence(
                        report_id=report_id,
                        name=attachment.name,
                        content_type=attachment.content_type,
                        data=attachment.data,
                    )
                )
            await session.commit()
            report = await session.get(MemberReport, report_id)
            assert report is not None
            return report, True
        existing = await session.scalar(
            select(MemberReport).where(
                MemberReport.reporter_id == reporter,
                MemberReport.source_type == source_type,
                MemberReport.source_id == source_id,
                MemberReport.status.in_(["OPEN", "ESCALATED"]),
            )
        )
        if existing:
            return existing, False
    raise HTTPException(409, detail="Report changed during submission. Try again.")
