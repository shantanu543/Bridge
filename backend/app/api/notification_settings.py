from datetime import UTC, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import AuthenticatedMember, get_authenticated_member
from app.db import get_session
from app.models import NotificationPreference, PushDevice

router = APIRouter(prefix="/me", tags=["Notification settings"])


class Preferences(BaseModel):
    push_enabled: bool = True
    messages: bool = True
    connections: bool = True
    groups: bool = True
    referrals: bool = True
    quiet_start: int | None = Field(default=None, ge=0, le=23)
    quiet_end: int | None = Field(default=None, ge=0, le=23)
    timezone: str = Field(default="UTC", max_length=64)

    @model_validator(mode="after")
    def validate_hours(self) -> "Preferences":
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("Choose a valid timezone") from error
        if (self.quiet_start is None) != (self.quiet_end is None):
            raise ValueError("Both quiet hours are required")
        if self.quiet_start is not None and self.quiet_start == self.quiet_end:
            raise ValueError("Quiet hours must have different start and end hours")
        return self


@router.get("/notification-preferences", response_model=Preferences)
async def preferences(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> Preferences:
    row = await session.get(NotificationPreference, member.user.id)
    return Preferences.model_validate(row, from_attributes=True) if row else Preferences()


@router.put("/notification-preferences", response_model=Preferences)
async def save_preferences(
    body: Preferences,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> Preferences:
    values = body.model_dump()
    await session.execute(
        insert(NotificationPreference)
        .values(user_id=member.user.id, **values)
        .on_conflict_do_update(index_elements=[NotificationPreference.user_id], set_=values)
    )
    await session.commit()
    return body


class DeviceBody(BaseModel):
    token: str = Field(min_length=20, max_length=4096)


@router.put("/push-device")
async def register(
    body: DeviceBody,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    # A rotated token replaces the previous device token for this session.
    existing = await session.scalars(
        select(PushDevice).where(PushDevice.session_id == member.session.id)
    )
    for row in existing:
        row.active = False
    await session.execute(
        insert(PushDevice)
        .values(session_id=member.session.id, token=body.token, active=True)
        .on_conflict_do_update(
            index_elements=[PushDevice.token],
            set_={
                "session_id": member.session.id,
                "active": True,
                "registered_at": datetime.now(UTC),
            },
        )
    )
    await session.commit()
    return {"status": "registered"}


@router.delete("/push-device")
async def unregister(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    rows = await session.scalars(
        select(PushDevice).where(PushDevice.session_id == member.session.id)
    )
    for row in rows:
        row.active = False
    await session.commit()
    return {"status": "unregistered"}
