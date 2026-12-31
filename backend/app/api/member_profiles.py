"""Member-safe profile views and owner-controlled field visibility."""

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import and_, delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import AuthenticatedMember, get_authenticated_member
from app.db import get_session
from app.models import (
    BridgeUser,
    ConnectionRequest,
    DiscoveryDismissal,
    MemberBlock,
    MemberIntent,
    ProfessionalIntent,
    Profile,
    ProfilePrivacy,
)

router = APIRouter(tags=["Member profiles and privacy"])
DEFAULTS = {
    "full_name": "members",
    "headline": "members",
    "location": "members",
    "skills": "members",
    "intents": "members",
    "summary": "private",
    "current_role": "private",
    "current_company": "private",
    "work_history": "private",
    "education": "private",
    "projects": "private",
    "achievements": "private",
    "portfolio_links": "private",
}


async def connected(session: AsyncSession, owner: UUID, viewer: UUID) -> bool:
    return bool(
        await session.scalar(
            select(ConnectionRequest.id).where(
                ConnectionRequest.status == "ACCEPTED",
                or_(
                    and_(
                        ConnectionRequest.requester_id == owner,
                        ConnectionRequest.recipient_id == viewer,
                    ),
                    and_(
                        ConnectionRequest.requester_id == viewer,
                        ConnectionRequest.recipient_id == owner,
                    ),
                ),
            )
        )
    )


async def visible_fields(session: AsyncSession, owner: UUID, viewer: UUID) -> set[str]:
    privacy = await session.get(ProfilePrivacy, owner)
    choices = DEFAULTS | (privacy.fields if privacy else {})
    is_connected = await connected(session, owner, viewer)
    profile = await session.get(Profile, owner)
    if owner != viewer and (
        not profile
        or profile.confirmed_at is None
        or profile.visibility == "private"
        or (profile.visibility == "connections" and not is_connected)
    ):
        return set()
    return {
        key
        for key, audience in choices.items()
        if owner == viewer or audience == "members" or (audience == "connections" and is_connected)
    }


async def require_profile(session: AsyncSession, owner: UUID, viewer: UUID) -> Profile:
    profile = await session.get(Profile, owner)
    user = await session.get(BridgeUser, owner)
    blocked = await session.scalar(
        select(MemberBlock.id).where(
            or_(
                and_(MemberBlock.blocker_id == owner, MemberBlock.blocked_id == viewer),
                and_(MemberBlock.blocker_id == viewer, MemberBlock.blocked_id == owner),
            )
        )
    )
    if (
        not profile
        or not user
        or user.account_status != "active"
        or blocked
        or (
            owner != viewer
            and (
                profile.confirmed_at is None
                or profile.visibility == "private"
                or (
                    profile.visibility == "connections"
                    and not await connected(session, owner, viewer)
                )
            )
        )
    ):
        raise HTTPException(
            404, detail={"code": "profile_unavailable", "message": "Profile unavailable."}
        )
    return profile


class PrivacyBody(BaseModel):
    fields: dict[str, Literal["private", "connections", "members"]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def known_fields(self) -> "PrivacyBody":
        if set(self.fields) - set(DEFAULTS):
            raise ValueError("Unknown profile visibility field")
        return self


@router.get("/me/profile-privacy")
async def get_privacy(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    row = await session.get(ProfilePrivacy, member.user.id)
    return {"fields": DEFAULTS | (row.fields if row else {})}


@router.put("/me/profile-privacy")
async def save_privacy(
    body: PrivacyBody,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    fields = DEFAULTS | body.fields
    await session.execute(
        insert(ProfilePrivacy)
        .values(user_id=member.user.id, fields=fields)
        .on_conflict_do_update(index_elements=[ProfilePrivacy.user_id], set_={"fields": fields})
    )
    await session.commit()
    return {"fields": fields}


@router.get("/members/{member_id}/profile")
async def member_profile(
    member_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    profile = await require_profile(session, member_id, member.user.id)
    allowed = await visible_fields(session, member_id, member.user.id)
    output: dict[str, Any] = {"user_id": str(member_id), "full_name": "Bridge member"}
    for key in allowed - {"intents"}:
        output[key] = getattr(profile, key)
    if "intents" in allowed:
        output["intents"] = list(
            await session.scalars(
                select(ProfessionalIntent.label)
                .join(MemberIntent, MemberIntent.intent_id == ProfessionalIntent.id)
                .where(MemberIntent.user_id == member_id)
            )
        )
    return output


@router.put("/members/{member_id}/dismiss")
async def dismiss(
    member_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await require_profile(session, member_id, member.user.id)
    if member_id == member.user.id:
        raise HTTPException(400, detail="Cannot dismiss your own profile")
    await session.execute(
        insert(DiscoveryDismissal)
        .values(user_id=member.user.id, member_id=member_id)
        .on_conflict_do_nothing(
            index_elements=[DiscoveryDismissal.user_id, DiscoveryDismissal.member_id]
        )
    )
    await session.commit()
    return {"status": "dismissed"}


@router.delete("/members/{member_id}/dismiss")
async def undo_dismiss(
    member_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await session.execute(
        delete(DiscoveryDismissal).where(
            DiscoveryDismissal.user_id == member.user.id, DiscoveryDismissal.member_id == member_id
        )
    )
    await session.commit()
    return {"status": "restored"}
