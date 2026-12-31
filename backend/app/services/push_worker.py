"""Run with PYTHONPATH=backend python -m app.services.push_worker."""

import asyncio
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import google.auth
from app.core.config import get_settings
from app.db import create_engine, create_session_factory
from app.models import (
    BridgeNotification,
    BridgeUser,
    NotificationPreference,
    PushDelivery,
    PushDevice,
    UserSession,
)
from google.auth.transport.requests import AuthorizedSession
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert


def allowed(preference: NotificationPreference | None, kind: str, now: datetime) -> str:
    if preference is None:
        return "SEND"
    if not preference.push_enabled:
        return "SKIP"
    category = (
        "messages"
        if kind == "DIRECT_MESSAGE"
        else "connections"
        if kind.startswith("CONNECTION")
        else "referrals"
        if kind.startswith("REFERRAL")
        else "groups"
    )
    if not getattr(preference, category):
        return "SKIP"
    if preference.quiet_start is not None and preference.quiet_end is not None:
        hour = now.astimezone(ZoneInfo(preference.timezone)).hour
        start, end = preference.quiet_start, preference.quiet_end
        if (start < end and start <= hour < end) or (start > end and (hour >= start or hour < end)):
            return "DEFER"
    return "SEND"


def send_fcm(token: str, notification_id: str, project: str) -> int:
    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/firebase.messaging"]
    )
    with AuthorizedSession(credentials) as http:
        # Generic text avoids exposing member names or message contents on lock screens.
        response = http.post(
            f"https://fcm.googleapis.com/v1/projects/{project}/messages:send",
            json={
                "message": {
                    "token": token,
                    "data": {"notification_id": notification_id},
                    "android": {"priority": "normal", "ttl": "3600s"},
                }
            },
            timeout=15,
        )
        if response.status_code == 404:
            details = response.json().get("error", {}).get("details", [])
            if any(item.get("errorCode") == "UNREGISTERED" for item in details):
                return 410
        return response.status_code


async def process_one() -> bool:
    settings = get_settings()
    if not settings.push_enabled or not settings.fcm_project_id:
        return False
    engine = create_engine()
    try:
        async with create_session_factory(engine)() as session:
            now = datetime.now(UTC)
            # Register delivery rows only for active sessions and recent notifications.
            candidates = await session.execute(
                select(BridgeNotification.id, PushDevice.id)
                .join(UserSession, UserSession.user_id == BridgeNotification.user_id)
                .join(PushDevice, PushDevice.session_id == UserSession.id)
                .where(
                    PushDevice.active.is_(True),
                    UserSession.revoked_at.is_(None),
                    UserSession.refresh_expires_at > now,
                    BridgeNotification.created_at >= PushDevice.registered_at,
                    BridgeNotification.created_at > now - timedelta(days=1),
                    ~select(PushDelivery.id)
                    .where(
                        PushDelivery.notification_id == BridgeNotification.id,
                        PushDelivery.device_id == PushDevice.id,
                    )
                    .exists(),
                )
                .limit(1000)
            )
            for nid, did in candidates:
                await session.execute(
                    insert(PushDelivery)
                    .values(notification_id=nid, device_id=did, status="PENDING", attempts=0)
                    .on_conflict_do_nothing(
                        index_elements=[PushDelivery.notification_id, PushDelivery.device_id]
                    )
                )
            await session.commit()
            delivery = await session.scalar(
                select(PushDelivery)
                .where(
                    PushDelivery.status == "PENDING",
                    (PushDelivery.retry_at.is_(None) | (PushDelivery.retry_at <= now)),
                )
                .order_by(PushDelivery.id)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if delivery is None:
                return False
            device = await session.get(PushDevice, delivery.device_id)
            notification = await session.get(BridgeNotification, delivery.notification_id)
            auth = await session.get(UserSession, device.session_id) if device else None
            user = await session.get(BridgeUser, notification.user_id) if notification else None
            if (
                not device
                or not notification
                or not auth
                or not user
                or not device.active
                or auth.revoked_at
                or auth.refresh_expires_at <= now
                or user.account_status != "active"
                or auth.user_id != notification.user_id
                or notification.read_at
                or notification.created_at < now - timedelta(days=1)
            ):
                delivery.status = "SKIPPED"
            else:
                preference = await session.get(NotificationPreference, notification.user_id)
                decision = allowed(preference, notification.kind, now)
                if decision == "SKIP":
                    delivery.status = "SKIPPED"
                elif decision == "DEFER":
                    delivery.retry_at = now + timedelta(minutes=5)
                else:
                    delivery.attempts += 1
                    try:
                        code = await asyncio.to_thread(
                            send_fcm, device.token, str(notification.id), settings.fcm_project_id
                        )
                    except Exception:
                        code = 503
                    if 200 <= code < 300:
                        delivery.status = "SENT"
                    elif code == 410:
                        device.active = False
                        delivery.status = "INVALID"
                    elif delivery.attempts >= 5:
                        delivery.status = "FAILED"
                    else:
                        delivery.retry_at = now + timedelta(
                            seconds=min(3600, 30 * 2**delivery.attempts)
                        )
            await session.commit()
            return True
    finally:
        await engine.dispose()


async def main() -> None:
    while True:
        if not await process_one():
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
