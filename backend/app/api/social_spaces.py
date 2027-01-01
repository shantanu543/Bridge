from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from app.api.auth import AuthenticatedMember, get_authenticated_member
from app.api.member_profiles import visible_fields
from app.db import get_session
from app.models import (
    BridgeNotification,
    BridgeUser,
    ChatAttachment,
    Cohort,
    CohortComment,
    CohortMembership,
    CohortPost,
    CohortReaction,
    ConnectionRequest,
    DirectConversation,
    DirectMessage,
    MemberBlock,
    Pod,
    PodInvitation,
    PodMembership,
    PodMessage,
    PodResource,
    Profile,
    ReferralPreference,
    ReferralRequest,
)
from app.services.content_safety import blocked_users
from app.services.reporting import submit_report

router = APIRouter(tags=["Community", "Chat", "Pods", "Referrals", "Safety"])


class TextBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=4000)


class PodCreate(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    goal: str = Field(min_length=10, max_length=500)
    guidelines: str | None = Field(default=None, max_length=2000)
    discoverable: bool = False
    duration_weeks: int = Field(default=4, ge=1, le=12)


class ReferralCreate(BaseModel):
    recipient_id: UUID
    company: str = Field(min_length=2, max_length=160)
    role: str = Field(min_length=2, max_length=160)
    message: str = Field(min_length=20, max_length=2000)


class ReferralPreferences(BaseModel):
    accepts_requests: bool = True
    monthly_cap: int | None = Field(default=None, ge=1, le=100)


class ReferralDecision(BaseModel):
    decision: str = Field(pattern="^(ACCEPTED|DECLINED)$")


class ReportCreate(BaseModel):
    reason: str = Field(pattern="^(HARASSMENT|SPAM|IMPERSONATION|INAPPROPRIATE|OTHER)$")
    details: str | None = Field(default=None, max_length=2000)


async def _ensure_connection(session: AsyncSession, first: UUID, second: UUID) -> None:
    request = await session.scalar(
        select(ConnectionRequest).where(
            ConnectionRequest.status == "ACCEPTED",
            or_(
                and_(
                    ConnectionRequest.requester_id == first,
                    ConnectionRequest.recipient_id == second,
                ),
                and_(
                    ConnectionRequest.requester_id == second,
                    ConnectionRequest.recipient_id == first,
                ),
            ),
        )
    )
    blocked = await session.scalar(
        select(MemberBlock.id).where(
            or_(
                and_(MemberBlock.blocker_id == first, MemberBlock.blocked_id == second),
                and_(MemberBlock.blocker_id == second, MemberBlock.blocked_id == first),
            )
        )
    )
    if request is None or blocked:
        raise HTTPException(
            403,
            detail={
                "code": "connection_required",
                "message": "An active, unblocked connection is required.",
            },
        )


def _pod_member_query(pod_id: UUID, user_id: UUID) -> Select[PodMembership]:
    return select(PodMembership).where(
        PodMembership.pod_id == pod_id, PodMembership.user_id == user_id
    )


@router.get("/cohorts/{cohort_id}/posts")
async def cohort_posts(
    cohort_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    cohort = await session.get(Cohort, cohort_id)
    membership = await session.scalar(
        select(CohortMembership).where(
            CohortMembership.cohort_id == cohort_id,
            CohortMembership.user_id == member.user.id,
            CohortMembership.status == "ACTIVE",
        )
    )
    if cohort is None or membership is None:
        raise HTTPException(
            403,
            detail={
                "code": "cohort_membership_required",
                "message": "Join this Cohort to view its discussions.",
            },
        )
    posts = list(
        await session.scalars(
            select(CohortPost)
            .where(
                CohortPost.cohort_id == cohort_id,
                CohortPost.hidden_at.is_(None),
                CohortPost.author_id.not_in(blocked_users(member.user.id)),
            )
            .order_by(CohortPost.created_at.desc())
            .limit(100)
        )
    )
    return [
        {
            "id": row.id,
            "author_id": row.author_id,
            "is_mine": row.author_id == member.user.id,
            "body": row.body,
            "created_at": row.created_at,
        }
        for row in posts
    ]


@router.post("/cohorts/{cohort_id}/posts", status_code=201)
async def create_cohort_post(
    cohort_id: UUID,
    body: TextBody,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await session.get(Cohort, cohort_id, with_for_update=True)
    membership = await session.scalar(
        select(CohortMembership).where(
            CohortMembership.cohort_id == cohort_id,
            CohortMembership.user_id == member.user.id,
            CohortMembership.status == "ACTIVE",
        )
    )
    if membership is None:
        raise HTTPException(
            403,
            detail={"code": "cohort_membership_required", "message": "Join this Cohort to post."},
        )
    row = CohortPost(
        id=uuid4(), cohort_id=cohort_id, author_id=member.user.id, body=body.body.strip()
    )
    session.add(row)
    recipient_ids = list(
        await session.scalars(
            select(CohortMembership.user_id).where(
                CohortMembership.cohort_id == cohort_id,
                CohortMembership.user_id != member.user.id,
                CohortMembership.status == "ACTIVE",
                CohortMembership.user_id.not_in(blocked_users(member.user.id)),
            )
        )
    )
    session.add_all(
        [
            BridgeNotification(
                id=uuid4(),
                user_id=user_id,
                kind="COHORT_POST",
                title="New Cohort discussion",
                body="A member shared a post in your Cohort.",
                payload={"cohort_id": str(cohort_id), "post_id": str(row.id)},
            )
            for user_id in recipient_ids
        ]
    )
    await session.commit()
    return {
        "id": row.id,
        "author_id": row.author_id,
        "is_mine": True,
        "body": row.body,
        "created_at": row.created_at,
    }


async def _accessible_post(session: AsyncSession, post_id: UUID, user_id: UUID) -> CohortPost:
    post = await session.get(CohortPost, post_id)
    if post is not None:
        await session.get(Cohort, post.cohort_id, with_for_update=True)
        await session.refresh(post, attribute_names=["hidden_at"])
    membership = (
        None
        if post is None
        else await session.scalar(
            select(CohortMembership.id).where(
                CohortMembership.cohort_id == post.cohort_id,
                CohortMembership.user_id == user_id,
                CohortMembership.status == "ACTIVE",
            )
        )
    )
    blocked = set(await session.scalars(blocked_users(user_id)))
    if (
        post is None
        or post.hidden_at is not None
        or membership is None
        or post.author_id in blocked
    ):
        raise HTTPException(
            404, detail={"code": "post_unavailable", "message": "Discussion unavailable."}
        )
    return post


@router.get("/cohort-posts/{post_id}/discussion")
async def post_discussion(
    post_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _accessible_post(session, post_id, member.user.id)
    comments = await session.scalars(
        select(CohortComment)
        .where(
            CohortComment.post_id == post_id,
            CohortComment.hidden_at.is_(None),
            CohortComment.author_id.not_in(blocked_users(member.user.id)),
        )
        .order_by(CohortComment.created_at)
        .limit(100)
    )
    count = await session.scalar(
        select(func.count())
        .select_from(CohortReaction)
        .where(
            CohortReaction.post_id == post_id,
            CohortReaction.user_id.not_in(blocked_users(member.user.id)),
        )
    )
    reacted = await session.scalar(
        select(CohortReaction.id).where(
            CohortReaction.post_id == post_id, CohortReaction.user_id == member.user.id
        )
    )
    return {
        "comments": [
            {
                "id": c.id,
                "author_id": c.author_id,
                "is_mine": c.author_id == member.user.id,
                "body": c.body,
            }
            for c in comments
        ],
        "reactions": count or 0,
        "reacted": reacted is not None,
    }


@router.post("/cohort-posts/{post_id}/comments", status_code=201)
async def comment_on_post(
    post_id: UUID,
    body: TextBody,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _accessible_post(session, post_id, member.user.id)
    row = CohortComment(
        id=uuid4(), post_id=post_id, author_id=member.user.id, body=body.body.strip()
    )
    session.add(row)
    await session.commit()
    return {
        "id": row.id,
        "author_id": row.author_id,
        "is_mine": row.author_id == member.user.id,
        "body": row.body,
    }


@router.put("/cohort-posts/{post_id}/reaction")
async def react_to_post(
    post_id: UUID,
    body: dict[str, bool],
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _accessible_post(session, post_id, member.user.id)
    await session.execute(select(CohortPost.id).where(CohortPost.id == post_id).with_for_update())
    row = await session.scalar(
        select(CohortReaction).where(
            CohortReaction.post_id == post_id, CohortReaction.user_id == member.user.id
        )
    )
    if body.get("reacted") and row is None:
        session.add(CohortReaction(post_id=post_id, user_id=member.user.id))
    elif not body.get("reacted") and row is not None:
        await session.delete(row)
    await session.commit()
    return {"reacted": bool(body.get("reacted"))}


# Bridge Pods: private by default; the capacity check is serialized with a Pod row lock.
@router.get("/pods")
async def list_pods(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    member_ids = select(PodMembership.pod_id).where(PodMembership.user_id == member.user.id)
    rows = list(
        await session.scalars(
            select(Pod)
            .where(or_(Pod.id.in_(member_ids), Pod.discoverable.is_(True)))
            .order_by(Pod.created_at.desc())
        )
    )
    result = []
    for row in rows:
        is_member = await session.scalar(
            select(PodMembership).where(
                PodMembership.pod_id == row.id, PodMembership.user_id == member.user.id
            )
        )
        count = await session.scalar(
            select(func.count()).select_from(PodMembership).where(PodMembership.pod_id == row.id)
        )
        result.append(
            {
                "id": row.id,
                "name": row.name,
                "goal": row.goal,
                "status": row.status,
                "expires_at": row.expires_at,
                "members": count or 0,
                "is_member": is_member is not None,
                "role": is_member.role if is_member else None,
                "discoverable": row.discoverable,
            }
        )
    return result


@router.post("/pods", status_code=201)
async def create_pod(
    body: PodCreate,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    now = datetime.now(UTC)
    row = Pod(
        id=uuid4(),
        name=body.name.strip(),
        goal=body.goal.strip(),
        guidelines=body.guidelines,
        discoverable=body.discoverable,
        expires_at=now + timedelta(weeks=body.duration_weeks),
        created_by=member.user.id,
    )
    session.add(row)
    await session.flush()
    session.add(PodMembership(id=uuid4(), pod_id=row.id, user_id=member.user.id, role="ADMIN"))
    await session.commit()
    return {
        "id": row.id,
        "name": row.name,
        "goal": row.goal,
        "status": row.status,
        "expires_at": row.expires_at,
        "members": 1,
        "is_member": True,
        "discoverable": row.discoverable,
    }


@router.post("/pods/{pod_id}/join")
async def join_pod(
    pod_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    pod = await session.scalar(select(Pod).where(Pod.id == pod_id).with_for_update())
    if (
        pod is None
        or pod.status != "ACTIVE"
        or pod.expires_at <= datetime.now(UTC)
        or not pod.discoverable
    ):
        raise HTTPException(
            404, detail={"code": "pod_unavailable", "message": "This Pod is unavailable to join."}
        )
    existing = await session.scalar(
        select(PodMembership).where(
            PodMembership.pod_id == pod_id, PodMembership.user_id == member.user.id
        )
    )
    if existing:
        return {"pod_id": str(pod_id), "joined": True}
    count = await session.scalar(
        select(func.count()).select_from(PodMembership).where(PodMembership.pod_id == pod_id)
    )
    if (count or 0) >= 10:
        raise HTTPException(
            409, detail={"code": "pod_full", "message": "This Pod has reached its 10-member limit."}
        )
    session.add(PodMembership(id=uuid4(), pod_id=pod_id, user_id=member.user.id))
    await session.commit()
    return {"pod_id": str(pod_id), "joined": True}


@router.post("/pods/{pod_id}/invitations/{invitee_id}", status_code=201)
async def invite_to_pod(
    pod_id: UUID,
    invitee_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    pod = await session.scalar(select(Pod).where(Pod.id == pod_id).with_for_update())
    admin = await session.scalar(
        select(PodMembership).where(
            PodMembership.pod_id == pod_id,
            PodMembership.user_id == member.user.id,
            PodMembership.role == "ADMIN",
        )
    )
    if not pod or not admin or pod.status != "ACTIVE" or pod.expires_at <= datetime.now(UTC):
        raise HTTPException(
            403, detail={"code": "pod_unavailable", "message": "Pod administration is unavailable."}
        )
    await _ensure_connection(session, member.user.id, invitee_id)
    existing_member = await session.scalar(
        select(PodMembership.id).where(
            PodMembership.pod_id == pod_id, PodMembership.user_id == invitee_id
        )
    )
    if existing_member:
        raise HTTPException(
            409, detail={"code": "already_member", "message": "This person is already a member."}
        )
    invitation = await session.scalar(
        select(PodInvitation).where(
            PodInvitation.pod_id == pod_id, PodInvitation.invitee_id == invitee_id
        )
    )
    if invitation is None:
        invitation = PodInvitation(
            id=uuid4(), pod_id=pod_id, invitee_id=invitee_id, status="PENDING"
        )
        session.add(invitation)
    elif invitation.status == "PENDING":
        raise HTTPException(
            409, detail={"code": "already_invited", "message": "An invitation is already pending."}
        )
    else:
        invitation.status = "PENDING"
    session.add(
        BridgeNotification(
            id=uuid4(),
            user_id=invitee_id,
            kind="POD_INVITATION",
            title="Bridge Pod invitation",
            body="A connection invited you to a private Pod.",
            payload={"invitation_id": str(invitation.id)},
        )
    )
    await session.commit()
    return {"id": invitation.id, "status": invitation.status}


@router.get("/pod-invitations")
async def pod_invitations(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = await session.execute(
        select(PodInvitation, Pod)
        .join(Pod, Pod.id == PodInvitation.pod_id)
        .where(PodInvitation.invitee_id == member.user.id, PodInvitation.status == "PENDING")
    )
    return [
        {"id": invitation.id, "pod_id": pod.id, "name": pod.name, "goal": pod.goal}
        for invitation, pod in rows
        if pod.status == "ACTIVE" and pod.expires_at > datetime.now(UTC)
    ]


@router.post("/pod-invitations/{invitation_id}/decision")
async def decide_pod_invitation(
    invitation_id: UUID,
    body: ReferralDecision,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    invitation = await session.scalar(
        select(PodInvitation)
        .where(PodInvitation.id == invitation_id, PodInvitation.invitee_id == member.user.id)
        .with_for_update()
    )
    if not invitation or invitation.status != "PENDING":
        raise HTTPException(
            404, detail={"code": "invitation_unavailable", "message": "Invitation unavailable."}
        )
    if body.decision == "ACCEPTED":
        pod = await session.scalar(select(Pod).where(Pod.id == invitation.pod_id).with_for_update())
        if not pod or pod.status != "ACTIVE" or pod.expires_at <= datetime.now(UTC):
            raise HTTPException(
                409, detail={"code": "pod_archived", "message": "This Pod is archived."}
            )
        count = await session.scalar(
            select(func.count()).select_from(PodMembership).where(PodMembership.pod_id == pod.id)
        )
        if (count or 0) >= 10:
            raise HTTPException(409, detail={"code": "pod_full", "message": "This Pod is full."})
        exists = await session.scalar(
            select(PodMembership.id).where(
                PodMembership.pod_id == pod.id, PodMembership.user_id == member.user.id
            )
        )
        if not exists:
            session.add(PodMembership(id=uuid4(), pod_id=pod.id, user_id=member.user.id))
    invitation.status = body.decision
    await session.commit()
    return {"id": invitation.id, "status": invitation.status}


@router.get("/pods/{pod_id}/members")
async def pod_members(
    pod_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    if not await session.scalar(_pod_member_query(pod_id, member.user.id)):
        raise HTTPException(
            403, detail={"code": "membership_required", "message": "Pod membership required."}
        )
    rows = await session.execute(
        select(PodMembership, Profile.full_name)
        .outerjoin(Profile, Profile.user_id == PodMembership.user_id)
        .where(PodMembership.pod_id == pod_id)
    )
    result = []
    for membership, name in rows:
        allowed = await visible_fields(session, membership.user_id, member.user.id)
        result.append(
            {
                "user_id": membership.user_id,
                "name": (name or "Bridge member") if "full_name" in allowed else "Bridge member",
                "role": membership.role,
            }
        )
    return result


@router.post("/pods/{pod_id}/members/{user_id}/{action}")
async def manage_pod_member(
    pod_id: UUID,
    user_id: UUID,
    action: str,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if action not in {"remove", "transfer"} or user_id == member.user.id:
        raise HTTPException(
            400, detail={"code": "invalid_action", "message": "Invalid member action."}
        )
    pod = await session.get(Pod, pod_id, with_for_update=True)
    admin = await session.scalar(
        select(PodMembership).where(
            PodMembership.pod_id == pod_id,
            PodMembership.user_id == member.user.id,
            PodMembership.role == "ADMIN",
        )
    )
    target = await session.scalar(
        select(PodMembership).where(
            PodMembership.pod_id == pod_id, PodMembership.user_id == user_id
        )
    )
    if not pod or not admin or not target:
        raise HTTPException(
            403, detail={"code": "admin_required", "message": "Pod admin required."}
        )
    if action == "remove":
        await session.delete(target)
    else:
        admin.role = "MEMBER"
        target.role = "ADMIN"
    await session.commit()
    return {"status": "updated"}


class ResourceCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    url: str = Field(pattern=r"^https://[^\s]+$", max_length=2048)


@router.get("/pods/{pod_id}/resources")
async def pod_resources(
    pod_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    if not await session.scalar(_pod_member_query(pod_id, member.user.id)):
        raise HTTPException(
            403, detail={"code": "membership_required", "message": "Pod membership required."}
        )
    rows = await session.scalars(
        select(PodResource)
        .where(
            PodResource.pod_id == pod_id,
            PodResource.author_id.not_in(blocked_users(member.user.id)),
        )
        .order_by(PodResource.created_at.desc())
    )
    return [
        {"id": r.id, "title": r.title, "url": r.url, "is_mine": r.author_id == member.user.id}
        for r in rows
    ]


@router.post("/pods/{pod_id}/resources", status_code=201)
async def add_pod_resource(
    pod_id: UUID,
    body: ResourceCreate,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if not await session.scalar(_pod_member_query(pod_id, member.user.id)):
        raise HTTPException(
            403, detail={"code": "membership_required", "message": "Pod membership required."}
        )
    pod = await session.get(Pod, pod_id, with_for_update=True)
    if not pod or pod.status != "ACTIVE" or pod.expires_at <= datetime.now(UTC):
        raise HTTPException(
            409, detail={"code": "pod_archived", "message": "This Pod is read only."}
        )
    row = PodResource(
        id=uuid4(), pod_id=pod_id, author_id=member.user.id, title=body.title.strip(), url=body.url
    )
    session.add(row)
    await session.commit()
    return {"id": row.id, "title": row.title, "url": row.url, "is_mine": True}


@router.post("/pods/{pod_id}/archive")
async def archive_pod(
    pod_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    admin = await session.scalar(
        select(PodMembership.id).where(
            PodMembership.pod_id == pod_id,
            PodMembership.user_id == member.user.id,
            PodMembership.role == "ADMIN",
        )
    )
    if not admin:
        raise HTTPException(
            403, detail={"code": "admin_required", "message": "Pod admin required."}
        )
    pod = await session.get(Pod, pod_id, with_for_update=True)
    if not pod:
        raise HTTPException(404)
    pod.status = "ARCHIVED"
    await session.commit()
    return {"status": pod.status}


@router.get("/pods/{pod_id}/messages")
async def pod_messages(
    pod_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    membership = await session.scalar(_pod_member_query(pod_id, member.user.id))
    if membership is None:
        raise HTTPException(
            403,
            detail={
                "code": "pod_membership_required",
                "message": "Only Pod members can view messages.",
            },
        )
    rows = list(
        await session.scalars(
            select(PodMessage)
            .where(
                PodMessage.pod_id == pod_id,
                PodMessage.sender_id.not_in(blocked_users(member.user.id)),
            )
            .order_by(PodMessage.created_at.desc())
            .limit(100)
        )
    )
    return [
        {
            "id": row.id,
            "sender_id": row.sender_id,
            "is_mine": row.sender_id == member.user.id,
            "body": row.body,
            "created_at": row.created_at,
        }
        for row in reversed(rows)
    ]


@router.post("/pods/{pod_id}/messages", status_code=201)
async def send_pod_message(
    pod_id: UUID,
    body: TextBody,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    membership = await session.scalar(_pod_member_query(pod_id, member.user.id))
    pod = await session.get(Pod, pod_id)
    if membership is None or pod is None:
        raise HTTPException(
            403,
            detail={
                "code": "pod_membership_required",
                "message": "Only Pod members can send messages.",
            },
        )
    if pod.status != "ACTIVE" or pod.expires_at <= datetime.now(UTC):
        raise HTTPException(
            409, detail={"code": "pod_archived", "message": "This Pod is read-only."}
        )
    row = PodMessage(id=uuid4(), pod_id=pod_id, sender_id=member.user.id, body=body.body.strip())
    session.add(row)
    recipient_ids = list(
        await session.scalars(
            select(PodMembership.user_id).where(
                PodMembership.pod_id == pod_id,
                PodMembership.user_id != member.user.id,
                PodMembership.user_id.not_in(blocked_users(member.user.id)),
            )
        )
    )
    session.add_all(
        [
            BridgeNotification(
                id=uuid4(),
                user_id=user_id,
                kind="POD_MESSAGE",
                title="New Pod message",
                body="A Pod member sent a message.",
                payload={"pod_id": str(pod_id)},
            )
            for user_id in recipient_ids
        ]
    )
    await session.commit()
    return {
        "id": row.id,
        "sender_id": row.sender_id,
        "is_mine": row.sender_id == member.user.id,
        "body": row.body,
        "created_at": row.created_at,
    }


@router.get("/referrals/preferences", response_model=ReferralPreferences)
async def referral_preferences(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> ReferralPreferences:
    row = await session.get(ReferralPreference, member.user.id)
    return (
        ReferralPreferences(accepts_requests=row.accepts_requests, monthly_cap=row.monthly_cap)
        if row
        else ReferralPreferences()
    )


@router.put("/referrals/preferences", response_model=ReferralPreferences)
async def update_referral_preferences(
    body: ReferralPreferences,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> ReferralPreferences:
    await session.scalar(
        select(BridgeUser).where(BridgeUser.id == member.user.id).with_for_update()
    )
    row = await session.get(ReferralPreference, member.user.id)
    if row is None:
        row = ReferralPreference(user_id=member.user.id)
        session.add(row)
    row.accepts_requests = body.accepts_requests
    row.monthly_cap = body.monthly_cap
    await session.commit()
    return body


# Referrals: accepted connection required and strict account-lifetime quota.
@router.get("/referrals/quota")
async def referral_quota(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    used = await session.scalar(
        select(func.count())
        .select_from(ReferralRequest)
        .where(ReferralRequest.requester_id == member.user.id)
    )
    return {"used": used or 0, "limit": 10, "remaining": max(0, 10 - (used or 0))}


@router.get("/referrals")
async def referral_history(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = list(
        await session.scalars(
            select(ReferralRequest)
            .where(
                or_(
                    ReferralRequest.requester_id == member.user.id,
                    ReferralRequest.recipient_id == member.user.id,
                )
            )
            .order_by(ReferralRequest.created_at.desc())
            .limit(100)
        )
    )
    return [
        {
            "id": row.id,
            "requester_id": row.requester_id,
            "recipient_id": row.recipient_id,
            "incoming": row.recipient_id == member.user.id,
            "company": row.company,
            "role": row.role,
            "message": row.message,
            "status": row.status,
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.post("/referrals", status_code=201)
async def create_referral(
    body: ReferralCreate,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _ensure_connection(session, member.user.id, body.recipient_id)
    # Lock both accounts in a stable order to serialize quota and preference checks.
    await session.execute(
        select(BridgeUser.id)
        .where(BridgeUser.id.in_([member.user.id, body.recipient_id]))
        .order_by(BridgeUser.id)
        .with_for_update()
    )
    preference = await session.get(ReferralPreference, body.recipient_id)
    if preference and not preference.accepts_requests:
        raise HTTPException(
            409,
            detail={
                "code": "referrals_disabled",
                "message": "This member is not accepting referral requests.",
            },
        )
    if preference and preference.monthly_cap is not None:
        now = datetime.now(UTC)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        received = await session.scalar(
            select(func.count())
            .select_from(ReferralRequest)
            .where(
                ReferralRequest.recipient_id == body.recipient_id,
                ReferralRequest.created_at >= month_start,
            )
        )
        if (received or 0) >= preference.monthly_cap:
            raise HTTPException(
                409,
                detail={
                    "code": "referral_cap_reached",
                    "message": "This member has reached their monthly referral limit.",
                },
            )
    duplicate = await session.scalar(
        select(ReferralRequest.id).where(
            ReferralRequest.requester_id == member.user.id,
            ReferralRequest.recipient_id == body.recipient_id,
            func.lower(ReferralRequest.company) == body.company.strip().lower(),
            func.lower(ReferralRequest.role) == body.role.strip().lower(),
            ReferralRequest.status == "SENT",
        )
    )
    if duplicate:
        raise HTTPException(
            409,
            detail={
                "code": "duplicate_referral",
                "message": "A request for this role is already pending.",
            },
        )
    used = await session.scalar(
        select(func.count())
        .select_from(ReferralRequest)
        .where(ReferralRequest.requester_id == member.user.id)
    )
    if (used or 0) >= 10:
        raise HTTPException(
            409,
            detail={
                "code": "referral_quota_reached",
                "message": "You have used all 10 referral requests available for this account.",
            },
        )
    row = ReferralRequest(
        id=uuid4(),
        requester_id=member.user.id,
        recipient_id=body.recipient_id,
        company=body.company.strip(),
        role=body.role.strip(),
        message=body.message.strip(),
    )
    session.add(row)
    session.add(
        BridgeNotification(
            id=uuid4(),
            user_id=body.recipient_id,
            kind="REFERRAL_REQUEST",
            title="Referral request",
            body="A connection asked you about a referral.",
            payload={"request_id": str(row.id)},
        )
    )
    await session.commit()
    return {"id": row.id, "status": row.status, "remaining": 9 - (used or 0)}


@router.post("/referrals/{request_id}/withdraw")
async def withdraw_referral(
    request_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    row = await session.get(ReferralRequest, request_id, with_for_update=True)
    if row is None or row.requester_id != member.user.id or row.status != "SENT":
        raise HTTPException(
            404,
            detail={
                "code": "referral_unavailable",
                "message": "Pending referral request unavailable.",
            },
        )
    row.status = "WITHDRAWN"
    session.add(
        BridgeNotification(
            user_id=row.recipient_id,
            kind="REFERRAL_WITHDRAWN",
            title="Referral request withdrawn",
            body="A connection withdrew their referral request.",
            payload={"request_id": str(row.id)},
        )
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.post("/referrals/{request_id}/decision")
async def decide_referral(
    request_id: UUID,
    body: ReferralDecision,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    row = await session.get(ReferralRequest, request_id, with_for_update=True)
    if row is None or row.recipient_id != member.user.id or row.status != "SENT":
        raise HTTPException(
            404,
            detail={
                "code": "referral_unavailable",
                "message": "This referral request is unavailable.",
            },
        )
    row.status = body.decision
    session.add(
        BridgeNotification(
            id=uuid4(),
            user_id=row.requester_id,
            kind="REFERRAL_DECISION",
            title="Referral request updated",
            body="Your referral request was "
            + ("accepted." if body.decision == "ACCEPTED" else "declined."),
            payload={"request_id": str(row.id)},
        )
    )
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.post("/members/{user_id}/reports", status_code=201)
async def report_member(
    user_id: UUID,
    body: ReportCreate,
    response: Response,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    if user_id == member.user.id or await session.get(BridgeUser, user_id) is None:
        raise HTTPException(
            404, detail={"code": "member_unavailable", "message": "Member not found."}
        )
    from app.api.chat import throttle

    await throttle(session, member.user.id, "content_report", 5)
    row, created = await submit_report(
        session, member.user.id, user_id, "PROFILE", user_id, body.reason, body.details
    )
    response.status_code = 201 if created else 200
    return {"id": row.id, "status": row.status, "message": "Your report has been sent for review."}


class ContentReport(ReportCreate):
    source_type: str = Field(
        pattern="^(COHORT_POST|COHORT_COMMENT|POD_MESSAGE|POD_RESOURCE|DIRECT_MESSAGE|REFERRAL)$"
    )
    source_id: UUID


@router.post("/reports", status_code=201)
async def report_content(
    body: ContentReport,
    response: Response,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    from app.api.chat import throttle

    models = {
        "COHORT_POST": CohortPost,
        "COHORT_COMMENT": CohortComment,
        "POD_MESSAGE": PodMessage,
        "POD_RESOURCE": PodResource,
        "DIRECT_MESSAGE": DirectMessage,
        "REFERRAL": ReferralRequest,
    }
    attachment = None
    row = await session.get(models[body.source_type], body.source_id)
    if row is None:
        raise HTTPException(404, detail="Content unavailable")
    if isinstance(row, (CohortPost, CohortComment)):
        post = await _accessible_post(
            session, row.id if isinstance(row, CohortPost) else row.post_id, member.user.id
        )
        if isinstance(row, CohortComment) and row.hidden_at is not None:
            raise HTTPException(404, detail="Content unavailable")
        author = row.author_id
        evidence = {"body": row.body, "cohort_id": str(post.cohort_id)}
    elif isinstance(row, DirectMessage):
        conversation = await session.get(DirectConversation, row.conversation_id)
        if conversation is None or member.user.id not in (
            conversation.member_low_id,
            conversation.member_high_id,
        ):
            raise HTTPException(404, detail="Content unavailable")
        author = row.sender_id
        evidence = {"body": row.body, "conversation_id": str(row.conversation_id)}
        if row.attachment_id:
            evidence["attachment_id"] = str(row.attachment_id)
            attachment = await session.get(ChatAttachment, row.attachment_id)
    elif isinstance(row, ReferralRequest):
        if member.user.id not in (row.requester_id, row.recipient_id):
            raise HTTPException(404, detail="Content unavailable")
        author = row.requester_id
        evidence = {"body": row.message, "company": row.company, "role": row.role}
    else:
        assert isinstance(row, (PodMessage, PodResource))
        if not await session.scalar(_pod_member_query(row.pod_id, member.user.id)):
            raise HTTPException(404, detail="Content unavailable")
        author = row.sender_id if isinstance(row, PodMessage) else row.author_id
        evidence = (
            {"body": row.body}
            if isinstance(row, PodMessage)
            else {"title": row.title, "url": row.url}
        )
        evidence["pod_id"] = str(row.pod_id)
    if author in set(await session.scalars(blocked_users(member.user.id))):
        raise HTTPException(404, detail="Content unavailable")
    if author == member.user.id:
        raise HTTPException(422, detail="You cannot report your own content")
    await throttle(session, member.user.id, "content_report", 5)
    report, created = await submit_report(
        session,
        member.user.id,
        author,
        body.source_type,
        body.source_id,
        body.reason,
        body.details,
        evidence,
        attachment,
    )
    response.status_code = 201 if created else 200
    return {"id": report.id, "status": report.status}
