"""Cohort membership, invitation and audited moderator operations."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import AuthenticatedMember, get_authenticated_member
from app.api.member_profiles import visible_fields
from app.db import get_session
from app.models import (
    BridgeNotification,
    BridgeUser,
    Cohort,
    CohortComment,
    CohortMembership,
    CohortModerationAction,
    CohortPost,
    MemberBlock,
    Profile,
)

router = APIRouter(tags=["Cohort membership and moderation"])


class CreateBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=3, max_length=120)
    topic: str = Field(min_length=2, max_length=100)
    description: str = Field(min_length=10, max_length=2000)
    visibility: Literal["PUBLIC", "PRIVATE"] = "PUBLIC"
    join_policy: Literal["OPEN", "APPROVAL", "INVITE"] = "OPEN"

    @model_validator(mode="after")
    def private_policy(self) -> "CreateBody":
        if self.visibility == "PRIVATE" and self.join_policy != "INVITE":
            raise ValueError("Private Cohorts require invitations")
        if not self.name.strip() or not self.topic.strip() or not self.description.strip():
            raise ValueError("Cohort fields cannot be blank")
        return self


async def membership(
    session: AsyncSession, cohort_id: UUID, user_id: UUID, moderator: bool = False
) -> CohortMembership:
    row = await session.scalar(
        select(CohortMembership).where(
            CohortMembership.cohort_id == cohort_id,
            CohortMembership.user_id == user_id,
            CohortMembership.status == "ACTIVE",
        )
    )
    if not row or (moderator and row.role != "MODERATOR"):
        raise HTTPException(
            403, detail={"code": "cohort_access_required", "message": "Cohort access unavailable."}
        )
    return row


async def card(session: AsyncSession, cohort: Cohort, user_id: UUID) -> dict:
    row = await session.scalar(
        select(CohortMembership).where(
            CohortMembership.cohort_id == cohort.id, CohortMembership.user_id == user_id
        )
    )
    count = await session.scalar(
        select(func.count())
        .select_from(CohortMembership)
        .where(CohortMembership.cohort_id == cohort.id, CohortMembership.status == "ACTIVE")
    )
    return {
        "id": cohort.id,
        "name": cohort.name,
        "topic": cohort.topic,
        "description": cohort.description,
        "members": count or 0,
        "joined": bool(row and row.status == "ACTIVE"),
        "visibility": cohort.visibility,
        "join_policy": cohort.join_policy,
        "membership_status": row.status if row else None,
        "role": row.role if row and row.status == "ACTIVE" else None,
        "is_owner": cohort.created_by == user_id,
    }


@router.get("/cohorts")
async def directory(
    q: str = Query(default="", max_length=100),
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    accessible = select(CohortMembership.cohort_id).where(
        CohortMembership.user_id == member.user.id,
        CohortMembership.status.in_(["ACTIVE", "INVITED"]),
    )
    query = select(Cohort).where(or_(Cohort.visibility == "PUBLIC", Cohort.id.in_(accessible)))
    if q.strip():
        query = query.where(
            or_(Cohort.name.ilike(f"%{q.strip()}%"), Cohort.topic.ilike(f"%{q.strip()}%"))
        )
    rows = await session.scalars(query.order_by(Cohort.name).limit(100))
    return [await card(session, row, member.user.id) for row in rows]


@router.post("/cohorts", status_code=201)
async def create(
    body: CreateBody,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    row = Cohort(
        id=uuid4(),
        name=body.name.strip(),
        topic=body.topic.strip(),
        description=body.description.strip(),
        visibility=body.visibility,
        join_policy=body.join_policy,
        created_by=member.user.id,
    )
    session.add(row)
    await session.flush()
    session.add(
        CohortMembership(
            cohort_id=row.id, user_id=member.user.id, role="MODERATOR", status="ACTIVE"
        )
    )
    await session.commit()
    return await card(session, row, member.user.id)


@router.post("/cohorts/{cohort_id}/join")
async def join(
    cohort_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    cohort = await session.get(Cohort, cohort_id, with_for_update=True)
    row = await session.scalar(
        select(CohortMembership).where(
            CohortMembership.cohort_id == cohort_id, CohortMembership.user_id == member.user.id
        )
    )
    if not cohort or (row and row.status == "REMOVED"):
        raise HTTPException(404, detail="Cohort unavailable")
    if row and row.status == "ACTIVE":
        return {"status": "ACTIVE"}
    if row and row.status == "INVITED":
        row.status = "ACTIVE"
    elif cohort.visibility == "PUBLIC" and cohort.join_policy in {"OPEN", "APPROVAL"}:
        status = "ACTIVE" if cohort.join_policy == "OPEN" else "REQUESTED"
        if not row:
            row = CohortMembership(
                cohort_id=cohort_id, user_id=member.user.id, role="MEMBER", status=status
            )
            session.add(row)
        else:
            row.role, row.status = "MEMBER", status
    else:
        raise HTTPException(404, detail="Invitation required or Cohort unavailable")
    await session.commit()
    return {"status": row.status}


@router.post("/cohorts/{cohort_id}/leave")
async def leave(
    cohort_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    cohort = await session.get(Cohort, cohort_id, with_for_update=True)
    if not cohort:
        raise HTTPException(404)
    if cohort.created_by == member.user.id:
        raise HTTPException(409, detail="Transfer ownership before leaving this Cohort")
    row = await session.scalar(
        select(CohortMembership).where(
            CohortMembership.cohort_id == cohort_id, CohortMembership.user_id == member.user.id
        )
    )
    if not row or row.status not in {"ACTIVE", "REQUESTED", "INVITED"}:
        raise HTTPException(404, detail="Membership unavailable")
    row.status, row.role = "LEFT", "MEMBER"
    await session.commit()
    return {"status": "LEFT"}


@router.get("/cohorts/{cohort_id}/members")
async def members(
    cohort_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await membership(session, cohort_id, member.user.id)
    cohort = await session.get(Cohort, cohort_id)
    rows = await session.scalars(
        select(CohortMembership)
        .where(CohortMembership.cohort_id == cohort_id, CohortMembership.status == "ACTIVE")
        .limit(200)
    )
    result = []
    for row in rows:
        profile = await session.get(Profile, row.user_id)
        allowed = await visible_fields(session, row.user_id, member.user.id)
        result.append(
            {
                "user_id": row.user_id,
                "name": (profile.full_name or "Bridge member")
                if profile and "full_name" in allowed
                else "Bridge member",
                "role": row.role,
                "is_owner": bool(cohort and cohort.created_by == row.user_id),
                "is_self": row.user_id == member.user.id,
            }
        )
    return result


@router.get("/cohorts/{cohort_id}/requests")
async def requests(
    cohort_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await membership(session, cohort_id, member.user.id, moderator=True)
    rows = await session.scalars(
        select(CohortMembership)
        .where(CohortMembership.cohort_id == cohort_id, CohortMembership.status == "REQUESTED")
        .limit(100)
    )
    result = []
    for row in rows:
        profile = await session.get(Profile, row.user_id)
        allowed = await visible_fields(session, row.user_id, member.user.id)
        result.append(
            {
                "user_id": row.user_id,
                "name": (profile.full_name or "Bridge member")
                if profile and "full_name" in allowed
                else "Bridge member",
                "role": "REQUESTED",
            }
        )
    return result


class MemberAction(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["invite", "approve", "decline", "remove", "promote", "demote", "transfer"]
    reason: str = Field(default="Membership administration", min_length=1, max_length=2000)


@router.post("/cohorts/{cohort_id}/members/{user_id}")
async def manage_member(
    cohort_id: UUID,
    user_id: UUID,
    body: MemberAction,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    cohort = await session.get(Cohort, cohort_id, with_for_update=True)
    await membership(session, cohort_id, member.user.id, moderator=True)
    if not cohort or user_id == cohort.created_by or user_id == member.user.id:
        raise HTTPException(409, detail="Use ownership transfer or leave for this action")
    if body.action in {"promote", "demote", "transfer"} and cohort.created_by != member.user.id:
        raise HTTPException(403, detail="Only the owner can change moderators or ownership")
    target = await session.scalar(
        select(CohortMembership).where(
            CohortMembership.cohort_id == cohort_id, CohortMembership.user_id == user_id
        )
    )
    if body.action == "invite":
        if target and target.status == "INVITED":
            return {"status": "INVITED"}
        user = await session.get(BridgeUser, user_id)
        blocked = await session.scalar(
            select(MemberBlock.id).where(
                or_(
                    and_(
                        MemberBlock.blocker_id == user_id, MemberBlock.blocked_id == member.user.id
                    ),
                    and_(
                        MemberBlock.blocker_id == member.user.id, MemberBlock.blocked_id == user_id
                    ),
                )
            )
        )
        if (
            not user
            or user.account_status != "active"
            or blocked
            or (target and target.status == "ACTIVE")
        ):
            raise HTTPException(409, detail="Member cannot be invited")
        if target:
            target.status, target.role = "INVITED", "MEMBER"
        else:
            target = CohortMembership(
                cohort_id=cohort_id, user_id=user_id, role="MEMBER", status="INVITED"
            )
            session.add(target)
        session.add(
            BridgeNotification(
                user_id=user_id,
                kind="COHORT_INVITATION",
                title="Cohort invitation",
                body="You have been invited to a Cohort.",
                payload={"cohort_id": str(cohort_id)},
            )
        )
    elif not target:
        raise HTTPException(404, detail="Membership unavailable")
    elif body.action in {"approve", "decline"}:
        if target.status != "REQUESTED":
            raise HTTPException(409, detail="Pending request required")
        target.status = "ACTIVE" if body.action == "approve" else "LEFT"
    elif body.action == "remove":
        if target.role == "MODERATOR" and cohort.created_by != member.user.id:
            raise HTTPException(403, detail="Owner action required")
        target.status, target.role = "REMOVED", "MEMBER"
    elif body.action in {"promote", "demote", "transfer"}:
        if target.status != "ACTIVE":
            raise HTTPException(409, detail="Active membership required")
        target.role = "MEMBER" if body.action == "demote" else "MODERATOR"
        if body.action == "transfer":
            cohort.created_by = user_id
    session.add(
        CohortModerationAction(
            cohort_id=cohort_id,
            actor_id=member.user.id,
            target_id=user_id,
            action=body.action,
            reason=body.reason.strip(),
        )
    )
    await session.commit()
    return {"status": target.status if target else "updated"}


class PostAction(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["hide", "restore"]
    reason: str = Field(min_length=1, max_length=2000)


@router.post("/cohorts/{cohort_id}/posts/{post_id}/moderate")
async def moderate_post(
    cohort_id: UUID,
    post_id: UUID,
    body: PostAction,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await session.get(Cohort, cohort_id, with_for_update=True)
    await membership(session, cohort_id, member.user.id, moderator=True)
    post = await session.get(CohortPost, post_id, with_for_update=True)
    if not post or post.cohort_id != cohort_id:
        raise HTTPException(404, detail="Post unavailable")
    post.hidden_at = datetime.now(UTC) if body.action == "hide" else None
    session.add(
        CohortModerationAction(
            cohort_id=cohort_id,
            actor_id=member.user.id,
            target_id=post_id,
            action=body.action,
            reason=body.reason.strip(),
        )
    )
    await session.commit()
    return {"status": "hidden" if post.hidden_at else "visible"}


@router.get("/cohorts/{cohort_id}/moderation")
async def moderation_history(
    cohort_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await membership(session, cohort_id, member.user.id, moderator=True)
    rows = await session.scalars(
        select(CohortModerationAction)
        .where(CohortModerationAction.cohort_id == cohort_id)
        .order_by(CohortModerationAction.created_at.desc())
        .limit(100)
    )
    return [
        {
            "id": row.id,
            "action": row.action,
            "target_id": row.target_id,
            "reason": row.reason,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.post("/cohorts/{cohort_id}/comments/{comment_id}/moderate")
async def moderate_comment(
    cohort_id: UUID,
    comment_id: UUID,
    body: PostAction,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await session.get(Cohort, cohort_id, with_for_update=True)
    await membership(session, cohort_id, member.user.id, moderator=True)
    comment = await session.get(CohortComment, comment_id, with_for_update=True)
    post = await session.get(CohortPost, comment.post_id) if comment else None
    if not comment or not post or post.cohort_id != cohort_id:
        raise HTTPException(404, detail="Comment unavailable")
    comment.hidden_at = datetime.now(UTC) if body.action == "hide" else None
    session.add(
        CohortModerationAction(
            cohort_id=cohort_id,
            actor_id=member.user.id,
            target_id=comment_id,
            action="comment_" + body.action,
            reason=body.reason,
        )
    )
    await session.commit()
    return {"status": "hidden" if comment.hidden_at else "visible"}
