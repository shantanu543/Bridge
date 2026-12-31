"""GitHub sign-in without email-based account merging or profile imports."""

import asyncio
import base64
import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID, uuid4

import requests
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import _enforce_rate_limit, _issue_session, _pepper
from app.core.config import Settings, get_settings
from app.core.tokens import keyed_hash, new_opaque_token, sha256_hex
from app.db import get_session
from app.models import AuthChallenge, BridgeUser, LinkedIdentity, Profile

router = APIRouter(prefix="/auth/github", tags=["GitHub authentication"])


def configured(settings: Settings) -> None:
    if (
        not settings.github_client_id
        or not settings.github_client_secret
        or not settings.github_callback_url
    ):
        raise HTTPException(
            503,
            detail={"code": "github_unavailable", "message": "GitHub sign-in is not configured."},
        )
    if settings.environment != "dev" and not settings.github_callback_url.startswith("https://"):
        raise HTTPException(503, detail="GitHub requires an HTTPS callback in hosted environments")


@router.post("/start")
async def start(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict:
    configured(settings)
    await _enforce_rate_limit(session, request, "github_start", ["request"], 10, settings)
    state, polling_secret = new_opaque_token(), new_opaque_token()
    verifier = keyed_hash(state, _pepper(settings))
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    row = AuthChallenge(
        id=uuid4(),
        purpose="github_pending",
        code_hash=sha256_hex(state),
        nonce_hash=sha256_hex(polling_secret),
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    session.add(row)
    await session.commit()
    parameters = {
        "client_id": settings.github_client_id,
        "redirect_uri": settings.github_callback_url,
        "scope": "read:user",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "allow_signup": "false",
    }
    return {
        "challenge_id": row.id,
        "polling_secret": polling_secret,
        "authorization_url": "https://github.com/login/oauth/authorize?" + urlencode(parameters),
    }


def fetch_identity(code: str, verifier: str, settings: Settings) -> dict:
    # Token exists only inside this call and is never stored or returned to Android.
    response = requests.post(
        "https://github.com/login/oauth/access_token",
        headers={"Accept": "application/json"},
        data={
            "client_id": settings.github_client_id,
            "client_secret": settings.github_client_secret.get_secret_value()
            if settings.github_client_secret
            else "",
            "code": code,
            "redirect_uri": settings.github_callback_url,
            "code_verifier": verifier,
        },
        timeout=10,
    )
    response.raise_for_status()
    token = response.json().get("access_token")
    if not token:
        raise ValueError("GitHub authorization was rejected")
    profile = requests.get(
        "https://api.github.com/user",
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=10,
    )
    profile.raise_for_status()
    identity = profile.json()
    if not isinstance(identity.get("id"), int) or not isinstance(identity.get("login"), str):
        raise ValueError("GitHub identity unavailable")
    return {"id": str(identity["id"])}


@router.get("/callback", response_class=HTMLResponse)
async def callback(
    request: Request,
    state: str = "",
    code: str = "",
    error: str = "",
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> HTMLResponse:
    configured(settings)
    await _enforce_rate_limit(session, request, "github_callback", ["request"], 100, settings)
    if len(state) > 200 or len(code) > 1000:
        raise HTTPException(400, detail="Invalid GitHub callback")
    row = await session.scalar(
        select(AuthChallenge)
        .where(
            AuthChallenge.code_hash == sha256_hex(state),
            AuthChallenge.purpose == "github_pending",
            AuthChallenge.expires_at > datetime.now(UTC),
            AuthChallenge.consumed_at.is_(None),
        )
        .with_for_update()
    )
    if not row:
        raise HTTPException(400, detail="GitHub request expired. Return to Bridge and try again.")
    # Consume the provider state before network calls. Retrying starts a new flow.
    row.purpose = "github_failed"
    await session.commit()
    if error or not code:
        return HTMLResponse(
            "<h1>GitHub sign-in cancelled</h1><p>Return to Bridge.</p>",
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )
    try:
        identity = await asyncio.to_thread(
            fetch_identity, code, keyed_hash(state, _pepper(settings)), settings
        )
    except Exception as exception:
        raise HTTPException(
            502, detail="GitHub sign-in failed. Return to Bridge and try again."
        ) from exception
    linked = await session.scalar(
        select(LinkedIdentity).where(
            LinkedIdentity.issuer == "https://github.com", LinkedIdentity.subject == identity["id"]
        )
    )
    if linked:
        user = await session.get(BridgeUser, linked.user_id)
        if not user or user.account_status != "active":
            raise HTTPException(403, detail="Bridge account unavailable")
    else:
        user = BridgeUser(id=uuid4(), account_status="active")
        session.add(user)
        await session.flush()
        session.add(
            LinkedIdentity(
                user_id=user.id,
                provider="github",
                issuer="https://github.com",
                subject=identity["id"],
                provider_email_verified=False,
            )
        )
        session.add(Profile(user_id=user.id, visibility="private"))
    row.user_id = user.id
    row.purpose = "github_ready"
    await session.commit()
    return HTMLResponse(
        "<h1>GitHub sign-in complete</h1><p>Return to Bridge to continue.</p>",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


class CompleteBody(BaseModel):
    challenge_id: UUID
    polling_secret: str = Field(min_length=20, max_length=200)


@router.post("/complete")
async def complete(
    body: CompleteBody,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> dict:
    configured(settings)
    await _enforce_rate_limit(
        session, request, "github_poll", [body.challenge_id.hex], 400, settings
    )
    row = await session.scalar(
        select(AuthChallenge).where(AuthChallenge.id == body.challenge_id).with_for_update()
    )
    if (
        not row
        or not row.purpose.startswith("github_")
        or row.consumed_at
        or row.expires_at <= datetime.now(UTC)
        or not row.nonce_hash
        or not hmac.compare_digest(row.nonce_hash, sha256_hex(body.polling_secret))
    ):
        raise HTTPException(400, detail="GitHub request expired. Try again.")
    if row.purpose == "github_pending":
        return {"status": "pending"}
    if row.purpose != "github_ready" or not row.user_id:
        raise HTTPException(400, detail="GitHub sign-in was cancelled or failed.")
    user = await session.get(BridgeUser, row.user_id)
    if not user or user.account_status != "active":
        raise HTTPException(403, detail="Bridge account unavailable")
    row.consumed_at = datetime.now(UTC)
    result, _ = await _issue_session(session, user, settings, "Android GitHub sign-in")
    await session.commit()
    return {"status": "complete", "session": result.model_dump(mode="json")}
