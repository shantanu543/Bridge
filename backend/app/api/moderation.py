"""Restricted moderation queue for authorized reviewers."""

import base64
import json
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import AuthenticatedMember, get_authenticated_member
from app.db import get_session
from app.models import (
    BridgeUser,
    MemberReport,
    ModerationDecision,
    ModerationReviewer,
    ReportAttachmentEvidence,
    ReportEvidenceAccess,
)

router = APIRouter(prefix="/moderation", tags=["Moderation"])


async def reviewer(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> AuthenticatedMember:
    if await session.get(ModerationReviewer, member.user.id) is None:
        raise HTTPException(
            403, detail={"code": "reviewer_required", "message": "Reviewer access required."}
        )
    return member


class Decision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    outcome: Literal["DISMISSED", "ESCALATED", "SUSPENDED"]
    note: str = Field(min_length=5, max_length=2000)


@router.get("/reports")
async def queue(
    response: Response,
    member: AuthenticatedMember = Depends(reviewer),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    response.headers["Cache-Control"] = "no-store"
    rows = await session.scalars(
        select(MemberReport)
        .where(MemberReport.status == "OPEN")
        .order_by(MemberReport.created_at)
        .limit(100)
    )
    return [await report_payload(session, r, member.user.id) for r in rows]


async def report_payload(session: AsyncSession, report: MemberReport, viewer: UUID) -> dict:
    decisions = await session.scalars(
        select(ModerationDecision)
        .where(ModerationDecision.report_id == report.id)
        .order_by(ModerationDecision.created_at, ModerationDecision.id)
    )
    attachment = await session.execute(
        select(ReportAttachmentEvidence.name, ReportAttachmentEvidence.content_type).where(
            ReportAttachmentEvidence.report_id == report.id
        )
    )
    metadata = attachment.first()
    conflict = viewer in (report.reporter_id, report.reported_id)
    return {
        "id": report.id,
        "reported_id": report.reported_id,
        "source_type": report.source_type,
        "source_id": report.source_id,
        "evidence": report.evidence,
        "reason": report.reason,
        "details": report.details,
        "status": report.status,
        "created_at": report.created_at,
        "can_review": not conflict and report.status in ("OPEN", "ESCALATED"),
        "attachment": {"name": metadata.name, "content_type": metadata.content_type}
        if metadata and not conflict
        else None,
        "decisions": [
            {
                "outcome": d.outcome,
                "note": d.note,
                "reviewer_id": d.reviewer_id,
                "created_at": d.created_at,
            }
            for d in decisions
        ],
    }


@router.get("/reports/page")
async def paged_queue(
    response: Response,
    view: Literal["OPEN", "ESCALATED", "HISTORY", "ALL"] = "OPEN",
    cursor: str | None = Query(default=None, max_length=512),
    limit: int = Query(default=20, ge=1, le=50),
    member: AuthenticatedMember = Depends(reviewer),
    session: AsyncSession = Depends(get_session),
) -> dict:
    response.headers["Cache-Control"] = "no-store"
    query = select(MemberReport)
    if view == "HISTORY":
        query = query.where(MemberReport.status.in_(["DISMISSED", "SUSPENDED", "DUPLICATE"]))
    elif view != "ALL":
        query = query.where(MemberReport.status == view)
    if cursor:
        try:
            data = json.loads(base64.urlsafe_b64decode(cursor.encode()))
            timestamp = datetime.fromisoformat(data["time"])
            identifier = UUID(data["id"])
            if data["view"] != view or timestamp.tzinfo is None:
                raise ValueError()
        except (ValueError, KeyError, TypeError, UnicodeError):
            raise HTTPException(422, detail="Invalid queue cursor") from None
        query = query.where(
            or_(
                MemberReport.created_at < timestamp,
                and_(MemberReport.created_at == timestamp, MemberReport.id < identifier),
            )
        )
    rows = list(
        await session.scalars(
            query.order_by(MemberReport.created_at.desc(), MemberReport.id.desc()).limit(limit + 1)
        )
    )
    page = rows[:limit]
    next_cursor = None
    if len(rows) > limit:
        last = page[-1]
        next_cursor = base64.urlsafe_b64encode(
            json.dumps(
                {"time": last.created_at.isoformat(), "id": str(last.id), "view": view}
            ).encode()
        ).decode()
    return {
        "items": [await report_payload(session, r, member.user.id) for r in page],
        "next_cursor": next_cursor,
    }


@router.get("/reports/{report_id}/attachment")
async def attachment_evidence(
    report_id: UUID,
    member: AuthenticatedMember = Depends(reviewer),
    session: AsyncSession = Depends(get_session),
) -> Response:
    report = await session.get(MemberReport, report_id)
    if report is None:
        raise HTTPException(404, detail="Evidence unavailable")
    if member.user.id in (report.reporter_id, report.reported_id):
        raise HTTPException(403, detail="Review another report")
    evidence = await session.get(ReportAttachmentEvidence, report_id)
    if evidence is None:
        raise HTTPException(404, detail="Attachment evidence unavailable")
    session.add(ReportEvidenceAccess(report_id=report_id, reviewer_id=member.user.id))
    await session.commit()
    return Response(
        content=evidence.data,
        media_type=evidence.content_type,
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": "attachment",
        },
    )


@router.post("/reports/{report_id}/decision")
async def decide(
    report_id: UUID,
    body: Decision,
    member: AuthenticatedMember = Depends(reviewer),
    session: AsyncSession = Depends(get_session),
) -> dict:
    report = await session.scalar(
        select(MemberReport).where(MemberReport.id == report_id).with_for_update()
    )
    if report is None or report.status not in ("OPEN", "ESCALATED"):
        raise HTTPException(
            404, detail={"code": "report_unavailable", "message": "Open report unavailable."}
        )
    if report.reporter_id == member.user.id or report.reported_id == member.user.id:
        raise HTTPException(403, detail={"code": "conflict", "message": "Review another report."})
    if report.status == "ESCALATED" and body.outcome == "ESCALATED":
        raise HTTPException(409, detail="Report is already escalated")
    if body.outcome == "SUSPENDED":
        user = await session.get(BridgeUser, report.reported_id, with_for_update=True)
        if user:
            user.account_status = "suspended"
    report.status = body.outcome
    session.add(
        ModerationDecision(
            report_id=report.id,
            reviewer_id=member.user.id,
            outcome=body.outcome,
            note=body.note.strip(),
        )
    )
    await session.commit()
    return {"id": report.id, "status": report.status}


@router.get("/access")
async def access(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    return {"reviewer": await session.get(ModerationReviewer, member.user.id) is not None}
