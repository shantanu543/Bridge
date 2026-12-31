"""Owner-only personal profile exports."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import AuthenticatedMember, _pepper, get_authenticated_member
from app.core.config import Settings, get_settings
from app.core.email_delivery import send_security_code
from app.core.tokens import keyed_hash, new_opaque_token, new_verification_code, sha256_hex
from app.db import get_session
from app.models import (
    AccountDeletionRequest,
    AuthChallenge,
    BridgeUser,
    ChatAttachment,
    LinkedIdentity,
    PasswordCredential,
    PersonalDataExport,
    Profile,
    ProfileFieldProvenance,
    UserSession,
)

router = APIRouter(prefix="/me", tags=["Privacy"])


@router.post("/exports", status_code=202)
async def request_export(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    row = PersonalDataExport(id=uuid4(), user_id=member.user.id, status="QUEUED")
    session.add(row)
    await session.commit()
    return {"id": str(row.id), "status": row.status}


@router.get("/exports")
async def list_exports(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, str | None]]:
    rows = await session.scalars(
        select(PersonalDataExport)
        .where(PersonalDataExport.user_id == member.user.id)
        .order_by(PersonalDataExport.created_at.desc())
        .limit(20)
    )
    return [
        {
            "id": str(row.id),
            "status": row.status,
            "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        }
        for row in rows
    ]


@router.post("/exports/{export_id}/download-token")
async def issue_download_token(
    export_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict[str, str]:
    row = await session.scalar(
        select(PersonalDataExport)
        .where(PersonalDataExport.id == export_id, PersonalDataExport.user_id == member.user.id)
        .with_for_update()
    )
    now = datetime.now(UTC)
    if row is None or row.status != "READY" or row.expires_at is None or row.expires_at <= now:
        raise HTTPException(
            404, detail={"code": "export_unavailable", "message": "Export is unavailable."}
        )
    token = new_opaque_token()
    row.download_hash = sha256_hex(token)
    row.expires_at = min(row.expires_at, now + timedelta(minutes=10))
    await session.commit()
    return {"token": token}


@router.post("/exports/{export_id}/download")
async def download_export(
    export_id: UUID,
    body: dict[str, str],
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    import hmac

    row = await session.scalar(
        select(PersonalDataExport)
        .where(PersonalDataExport.id == export_id, PersonalDataExport.user_id == member.user.id)
        .with_for_update()
    )
    if (
        row is None
        or row.status != "READY"
        or row.expires_at is None
        or row.expires_at <= datetime.now(UTC)
        or not row.download_hash
        or not hmac.compare_digest(row.download_hash, sha256_hex(body.get("token", "")))
    ):
        raise HTTPException(
            404, detail={"code": "export_unavailable", "message": "Export is unavailable."}
        )
    row.download_hash = None
    payload = row.payload or {}
    await session.commit()
    return payload


class DeletionConfirmation(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


@router.post("/account/deletion/challenge", status_code=202)
async def deletion_challenge(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    if not member.user.email or not member.user.email_verified_at:
        raise HTTPException(
            409,
            detail={"code": "verified_email_required", "message": "A verified email is required."},
        )
    pepper = _pepper(settings)
    now = datetime.now(UTC)
    recent = await session.scalar(
        select(AuthChallenge).where(
            AuthChallenge.user_id == member.user.id,
            AuthChallenge.purpose == "account_delete",
            AuthChallenge.created_at > now - timedelta(seconds=60),
        )
    )
    if recent:
        raise HTTPException(
            429,
            detail={
                "code": "retry_later",
                "message": "Wait one minute before requesting another code.",
            },
        )
    code = new_verification_code()
    session.add(
        AuthChallenge(
            purpose="account_delete",
            user_id=member.user.id,
            code_hash=keyed_hash(code, pepper),
            expires_at=now + timedelta(minutes=10),
        )
    )
    await session.commit()
    try:
        await send_security_code(member.user.email, code, "delete_account")
    except Exception as error:
        raise HTTPException(
            503,
            detail={"code": "email_unavailable", "message": "Could not send confirmation email."},
        ) from error
    return {"message": "Confirmation code sent to your verified email."}


@router.post("/account/deletion/confirm")
async def confirm_deletion(
    body: DeletionConfirmation,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    import hmac

    now = datetime.now(UTC)
    user = await session.scalar(
        select(BridgeUser).where(BridgeUser.id == member.user.id).with_for_update()
    )
    challenge = await session.scalar(
        select(AuthChallenge)
        .where(
            AuthChallenge.user_id == member.user.id,
            AuthChallenge.purpose == "account_delete",
            AuthChallenge.consumed_at.is_(None),
            AuthChallenge.expires_at > now,
        )
        .order_by(AuthChallenge.created_at.desc())
        .with_for_update()
        .limit(1)
    )
    if user is None or challenge is None or challenge.attempts >= 5:
        raise HTTPException(
            400, detail={"code": "invalid_code", "message": "Request a new confirmation code."}
        )
    challenge.attempts += 1
    if not hmac.compare_digest(challenge.code_hash, keyed_hash(body.code, _pepper(settings))):
        await session.commit()
        raise HTTPException(
            400, detail={"code": "invalid_code", "message": "Confirmation code is invalid."}
        )
    challenge.consumed_at = now
    session.add(AccountDeletionRequest(user_id=user.id, status="COMPLETED", completed_at=now))
    await session.execute(
        update(UserSession).where(UserSession.user_id == user.id).values(revoked_at=now)
    )
    await session.execute(delete(LinkedIdentity).where(LinkedIdentity.user_id == user.id))
    await session.execute(delete(PasswordCredential).where(PasswordCredential.user_id == user.id))
    await session.execute(
        delete(ProfileFieldProvenance).where(ProfileFieldProvenance.user_id == user.id)
    )
    await session.execute(delete(PersonalDataExport).where(PersonalDataExport.user_id == user.id))
    await session.execute(delete(ChatAttachment).where(ChatAttachment.owner_id == user.id))
    profile = await session.get(Profile, user.id)
    if profile:
        profile.full_name = None
        profile.headline = None
        profile.current_role = None
        profile.current_company = None
        profile.summary = None
        profile.years_experience = None
        profile.location = None
        profile.timezone = None
        profile.work_history = []
        profile.education = []
        profile.skills = []
        profile.projects = []
        profile.achievements = []
        profile.certifications = []
        profile.portfolio_links = []
        profile.visibility = "private"
        profile.published_at = None
        profile.confirmed_at = None
    user.email = None
    user.email_verified_at = None
    user.account_status = "deleted"
    user.deleted_at = now
    await session.commit()
    return {
        "status": "COMPLETED",
        "message": "Account access revoked and profile removed. Shared content and backups may remain under retention policies.",
    }
