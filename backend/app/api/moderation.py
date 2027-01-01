"""Restricted moderation queue for authorized reviewers."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import AuthenticatedMember, get_authenticated_member
from app.db import get_session
from app.models import BridgeUser, MemberReport, ModerationDecision, ModerationReviewer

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
    member: AuthenticatedMember = Depends(reviewer),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = await session.scalars(
        select(MemberReport)
        .where(MemberReport.status == "OPEN")
        .order_by(MemberReport.created_at)
        .limit(100)
    )
    return [
        {
            "id": r.id,
            "can_review": member.user.id not in (r.reporter_id, r.reported_id),
            "reported_id": r.reported_id,
            "source_type": r.source_type,
            "source_id": r.source_id,
            "evidence": r.evidence,
            "reason": r.reason,
            "details": r.details,
            "created_at": r.created_at,
        }
        for r in rows
    ]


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
    if report is None or report.status != "OPEN":
        raise HTTPException(
            404, detail={"code": "report_unavailable", "message": "Open report unavailable."}
        )
    if report.reporter_id == member.user.id or report.reported_id == member.user.id:
        raise HTTPException(403, detail={"code": "conflict", "message": "Review another report."})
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
