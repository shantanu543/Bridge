"""PostgreSQL journeys run only against an explicitly supplied disposable database."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.core.config import get_settings
from app.core.tokens import sha256_hex
from app.main import app
from app.models import Base, BridgeUser, ConnectionRequest, Profile, UserSession
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


@pytest.fixture
def journey(monkeypatch):
    url = os.environ.get("BRIDGE_INTEGRATION_DATABASE_URL")
    if not url:
        pytest.skip("Set BRIDGE_INTEGRATION_DATABASE_URL to a disposable PostgreSQL database")
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("GITHUB_CLIENT_ID", "")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "")
    monkeypatch.setenv("GITHUB_CALLBACK_URL", "")
    monkeypatch.setenv("EMAIL_TOKEN_PEPPER", "synthetic-integration-pepper-at-least-32-characters")
    monkeypatch.setenv("PUSH_ENABLED", "false")
    monkeypatch.setenv("FCM_PROJECT_ID", "")
    get_settings.cache_clear()
    if not url.rsplit("/", 1)[-1].endswith("_test"):
        pytest.fail("Integration database name must end in _test")
    engine = create_engine(url.replace("+asyncpg", "+psycopg"))
    Base.metadata.create_all(engine)
    members = []
    now = datetime.now(UTC)
    with Session(engine) as session:
        for index in range(3):
            user = BridgeUser(
                id=uuid4(), email=f"journey-{uuid4()}@example.com", account_status="active"
            )
            session.add(user)
            session.flush()
            token = str(uuid4())
            session.add(
                UserSession(
                    id=uuid4(),
                    family_id=uuid4(),
                    user_id=user.id,
                    access_token_hash=sha256_hex(token),
                    refresh_token_hash=sha256_hex(str(uuid4())),
                    access_expires_at=now + timedelta(hours=1),
                    refresh_expires_at=now + timedelta(days=1),
                )
            )
            session.add(
                Profile(
                    user_id=user.id,
                    full_name=f"Synthetic member {index}",
                    headline="Integration test",
                    visibility="members",
                    confirmed_at=now,
                )
            )
            members.append((str(user.id), {"Authorization": "Bearer " + token}))
        session.add(
            ConnectionRequest(
                id=uuid4(),
                requester_id=members[0][0],
                recipient_id=members[1][0],
                status="ACCEPTED",
            )
        )
        session.commit()
    with TestClient(app) as client:
        yield client, members
    Base.metadata.drop_all(engine)
    engine.dispose()
    get_settings.cache_clear()


def test_private_pod_invitation_resources_and_archive(journey):
    client, members = journey
    owner, guest, outsider = members
    response = client.post(
        "/api/v1/pods",
        headers=owner[1],
        json={"name": "Synthetic Pod", "goal": "Exercise private member journeys"},
    )
    assert response.status_code == 201, response.text
    pod = response.json()["id"]
    assert client.get(f"/api/v1/pods/{pod}/messages", headers=outsider[1]).status_code == 403
    invitation = client.post(f"/api/v1/pods/{pod}/invitations/{guest[0]}", headers=owner[1])
    assert invitation.status_code == 201, invitation.text
    invite = invitation.json()["id"]
    assert (
        client.post(
            f"/api/v1/pod-invitations/{invite}/decision",
            headers=outsider[1],
            json={"decision": "ACCEPTED"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/pod-invitations/{invite}/decision",
            headers=guest[1],
            json={"decision": "ACCEPTED"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/pods/{pod}/resources",
            headers=guest[1],
            json={"title": "Example", "url": "https://example.com"},
        ).status_code
        == 201
    )
    assert client.post(f"/api/v1/pods/{pod}/archive", headers=guest[1]).status_code == 403
    assert client.post(f"/api/v1/pods/{pod}/archive", headers=owner[1]).status_code == 200
    assert (
        client.post(
            f"/api/v1/pods/{pod}/messages",
            headers=guest[1],
            json={"body": "Must fail after archive"},
        ).status_code
        == 409
    )


def test_connections_visibility_is_private_to_connections(journey):
    client, members = journey
    owner, guest, outsider = members
    response = client.put(
        "/api/v1/me/profile",
        headers=owner[1],
        json={
            "full_name": "Synthetic private member",
            "headline": "Test profile",
            "visibility": "connections",
        },
    )
    assert response.status_code == 200, response.text
    assert client.post("/api/v1/me/profile/confirm", headers=owner[1]).status_code == 200
    visible = client.get("/api/v1/discover", headers=guest[1]).json()
    hidden = client.get("/api/v1/discover", headers=outsider[1]).json()
    assert owner[0] in [row["user_id"] for row in visible]
    assert owner[0] not in [row["user_id"] for row in hidden]


def test_referral_preferences_and_duplicate_quota(journey):
    client, members = journey
    owner, guest, _ = members
    assert (
        client.put(
            "/api/v1/referrals/preferences", headers=guest[1], json={"accepts_requests": False}
        ).status_code
        == 200
    )
    request = {
        "recipient_id": guest[0],
        "company": "Synthetic company",
        "role": "Test role",
        "message": "Synthetic referral request for integration testing.",
    }
    assert client.post("/api/v1/referrals", headers=owner[1], json=request).status_code == 409
    assert client.get("/api/v1/referrals/quota", headers=owner[1]).json()["used"] == 0
    client.put("/api/v1/referrals/preferences", headers=guest[1], json={"accepts_requests": True})
    sent = client.post("/api/v1/referrals", headers=owner[1], json=request)
    assert sent.status_code == 201, sent.text
    assert client.post("/api/v1/referrals", headers=owner[1], json=request).status_code == 409
    assert client.get("/api/v1/referrals/quota", headers=owner[1]).json()["used"] == 1
    path = "/api/v1/referrals/" + sent.json()["id"] + "/decision"
    assert client.post(path, headers=guest[1], json={"decision": "DECLINED"}).status_code == 200
    assert client.post(path, headers=guest[1], json={"decision": "ACCEPTED"}).status_code == 404
    assert client.get("/api/v1/referrals/quota", headers=owner[1]).json()["used"] == 1


def test_export_owner_only_and_single_use_download(journey):
    import asyncio

    from app.services.export_worker import process_one

    client, members = journey
    owner, _, outsider = members
    requested = client.post("/api/v1/me/exports", headers=owner[1])
    assert requested.status_code == 202, requested.text
    export = requested.json()["id"]
    assert asyncio.run(process_one())
    path = "/api/v1/me/exports/" + export
    assert client.post(path + "/download-token", headers=outsider[1]).status_code == 404
    token = client.post(path + "/download-token", headers=owner[1]).json()
    response = client.post(path + "/download", headers=owner[1], json=token)
    assert response.status_code == 200, response.text
    assert response.json()["profile"]["full_name"] == "Synthetic member 0"
    assert "password" not in response.json()
    assert client.post(path + "/download", headers=owner[1], json=token).status_code == 404


def test_withdrawal_requires_sender_and_keeps_quota(journey):
    client, members = journey
    owner, guest, outsider = members
    sent = client.post(
        "/api/v1/referrals",
        headers=owner[1],
        json={
            "recipient_id": guest[0],
            "company": "Synthetic company",
            "role": "Test role",
            "message": "Synthetic request to verify referral withdrawal.",
        },
    )
    assert sent.status_code == 201, sent.text
    path = "/api/v1/referrals/" + sent.json()["id"]
    for unauthorized in (guest, outsider):
        assert client.post(path + "/withdraw", headers=unauthorized[1]).status_code == 404
    assert client.post(path + "/withdraw", headers=owner[1]).json()["status"] == "WITHDRAWN"
    assert client.get("/api/v1/referrals/quota", headers=owner[1]).json()["used"] == 1
    assert client.post(path + "/withdraw", headers=owner[1]).status_code == 404
    assert (
        client.post(path + "/decision", headers=guest[1], json={"decision": "ACCEPTED"}).status_code
        == 404
    )


def test_chat_live_unread_receipts_attachments_and_limits(journey):
    client, members = journey
    sender, recipient, outsider = members
    assert client.get("/api/v1/auth/me", headers=sender[1]).status_code == 200

    sent = client.post(
        "/api/v1/members/" + recipient[0] + "/messages",
        headers=sender[1],
        json={"body": "Synthetic live message"},
    )
    assert sent.status_code == 201, sent.text
    conversation = client.get("/api/v1/conversations", headers=recipient[1]).json()[0]
    cid = conversation["id"]
    assert conversation["unread_count"] == 1
    assert (
        client.get(f"/api/v1/conversations/{cid}/messages", headers=outsider[1]).status_code == 404
    )
    with client.websocket_connect("/api/v1/chat/live", headers=recipient[1]) as socket:
        initial = socket.receive_json()
        assert initial["type"] == "sync"
        assert initial["conversations"][0]["unread_count"] == 1
        update = client.post(
            "/api/v1/members/" + recipient[0] + "/messages",
            headers=sender[1],
            json={"body": "Live update during connection"},
        )
        assert update.status_code == 201
        for _ in range(5):
            event = socket.receive_json()
            if event["type"] == "sync":
                assert event["conversations"][0]["unread_count"] == 2
                break
        else:
            pytest.fail("No live update received")
    with client.websocket_connect("/api/v1/chat/live", headers=recipient[1]) as reconnected:
        assert reconnected.receive_json()["conversations"][0]["unread_count"] == 2
    sent = update
    assert (
        client.post(
            f"/api/v1/conversations/{cid}/read",
            headers=recipient[1],
            json={"message_id": sent.json()["id"]},
        ).status_code
        == 200
    )
    assert client.get("/api/v1/conversations", headers=recipient[1]).json()[0]["unread_count"] == 0
    assert client.get(f"/api/v1/conversations/{cid}/messages", headers=sender[1]).json()[0]["read"]
    assert (
        client.post(
            f"/api/v1/conversations/{cid}/attachments?name=test.txt",
            headers=sender[1],
            content=b"unsupported",
        ).status_code
        == 415
    )
    attachment = client.post(
        f"/api/v1/conversations/{cid}/attachments?name=test.pdf",
        headers=sender[1],
        content=b"%PDF-1.4\nsynthetic test file",
    )
    assert attachment.status_code == 201, attachment.text
    aid = attachment.json()["id"]
    assert client.get("/api/v1/attachments/" + aid, headers=recipient[1]).status_code == 404
    assert (
        client.post(
            "/api/v1/members/" + recipient[0] + "/messages",
            headers=sender[1],
            json={"attachment_id": aid},
        ).status_code
        == 201
    )
    assert client.get("/api/v1/attachments/" + aid, headers=recipient[1]).status_code == 200
    assert client.get("/api/v1/attachments/" + aid, headers=outsider[1]).status_code == 404
    statuses = [
        client.post(
            "/api/v1/members/" + recipient[0] + "/messages",
            headers=sender[1],
            json={"body": "Synthetic rate check"},
        ).status_code
        for _ in range(30)
    ]
    assert statuses[-1] == 429
    assert (
        client.post(
            f"/api/v1/conversations/{cid}/read",
            headers=recipient[1],
            json={"message_id": sent.json()["id"]},
        ).status_code
        == 200
    )
    assert client.get("/api/v1/conversations", headers=recipient[1]).json()[0]["unread_count"] > 0
    assert (
        client.post(
            f"/api/v1/conversations/{cid}/attachments?name=oversize.pdf",
            headers=recipient[1],
            content=b"%PDF-" + b"x" * (2 * 1024 * 1024),
        ).status_code
        == 413
    )
    client.post("/api/v1/members/" + sender[0] + "/block", headers=recipient[1])
    assert client.get("/api/v1/attachments/" + aid, headers=recipient[1]).status_code == 403
    assert client.get("/api/v1/conversations", headers=recipient[1]).json() == []


def test_live_socket_rejects_missing_session(journey):
    client, _ = journey
    from starlette.websockets import WebSocketDisconnect

    with client.websocket_connect("/api/v1/chat/live") as socket:
        with pytest.raises(WebSocketDisconnect) as error:
            socket.receive_json()
        assert error.value.code == 4401


def test_demo_account_can_authenticate_before_live_connection(journey):
    client, members = journey
    user_id, headers = members[0]
    engine = create_engine(
        os.environ["BRIDGE_INTEGRATION_DATABASE_URL"].replace("+asyncpg", "+psycopg")
    )
    with Session(engine) as session:
        user = session.get(BridgeUser, user_id)
        user.email = "local-demo@bridge.invalid"
        session.commit()
    engine.dispose()
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["email"] is None


def test_notification_preferences_validate_and_remain_private(journey):
    client, members = journey
    owner, guest, _ = members
    path = "/api/v1/me/notification-preferences"
    assert client.get(path, headers=owner[1]).json()["push_enabled"]
    value = {
        "push_enabled": False,
        "messages": False,
        "quiet_start": 22,
        "quiet_end": 7,
        "timezone": "Asia/Kolkata",
    }
    assert client.put(path, headers=owner[1], json=value).status_code == 200
    assert not client.get(path, headers=owner[1]).json()["messages"]
    assert client.get(path, headers=guest[1]).json()["messages"]
    assert client.put(path, headers=owner[1], json={"quiet_start": 22}).status_code == 422
    assert client.put(path, headers=owner[1], json={"timezone": "Invalid/Zone"}).status_code == 422


def test_push_delivery_session_preferences_and_invalid_tokens(journey, monkeypatch):
    import asyncio

    from app.models import BridgeNotification, PushDelivery, PushDevice
    from app.services import push_worker
    from sqlalchemy import select

    client, members = journey
    owner = members[0]
    token = "synthetic-device-token-for-tests"
    assert (
        client.put("/api/v1/me/push-device", headers=owner[1], json={"token": token}).status_code
        == 200
    )
    monkeypatch.setenv("PUSH_ENABLED", "true")
    monkeypatch.setenv("FCM_PROJECT_ID", "synthetic-project")
    get_settings.cache_clear()
    engine = create_engine(
        os.environ["BRIDGE_INTEGRATION_DATABASE_URL"].replace("+asyncpg", "+psycopg")
    )
    with Session(engine) as session:
        session.add(
            BridgeNotification(
                user_id=owner[0],
                kind="DIRECT_MESSAGE",
                title="Test",
                body="Synthetic event",
                payload={},
            )
        )
        session.commit()
    calls = []
    monkeypatch.setattr(push_worker, "send_fcm", lambda *args: calls.append(args) or 200)
    assert asyncio.run(push_worker.process_one())
    assert len(calls) == 1
    assert not asyncio.run(push_worker.process_one())
    client.put(
        "/api/v1/me/notification-preferences", headers=owner[1], json={"push_enabled": False}
    )
    with Session(engine) as session:
        session.add(
            BridgeNotification(
                user_id=owner[0],
                kind="DIRECT_MESSAGE",
                title="Test",
                body="Must be suppressed",
                payload={},
            )
        )
        session.commit()
    assert asyncio.run(push_worker.process_one())
    assert len(calls) == 1
    with Session(engine) as session:
        statuses = list(session.scalars(select(PushDelivery.status)))
        assert sorted(statuses) == ["SENT", "SKIPPED"]
    client.delete("/api/v1/me/push-device", headers=owner[1])
    with Session(engine) as session:
        assert not session.scalar(select(PushDevice.active))
    engine.dispose()


def test_quiet_hours_cross_midnight():
    from app.models import NotificationPreference
    from app.services.push_worker import allowed

    preference = NotificationPreference(
        push_enabled=True,
        messages=True,
        connections=True,
        groups=True,
        referrals=True,
        quiet_start=22,
        quiet_end=7,
        timezone="UTC",
    )
    assert allowed(preference, "DIRECT_MESSAGE", datetime(2026, 12, 31, 23, tzinfo=UTC)) == "DEFER"
    assert allowed(preference, "DIRECT_MESSAGE", datetime(2026, 12, 31, 6, tzinfo=UTC)) == "DEFER"
    assert allowed(preference, "DIRECT_MESSAGE", datetime(2026, 12, 31, 7, tzinfo=UTC)) == "SEND"


def test_github_state_pkce_completion_and_replay(journey, monkeypatch):
    from urllib.parse import parse_qs, urlparse

    from app.api import github_auth
    from app.core.config import get_settings
    from pydantic import SecretStr

    client, _ = journey
    settings = get_settings()
    settings.github_client_id = "synthetic-github-client"
    settings.github_client_secret = SecretStr("synthetic-github-secret")
    settings.github_callback_url = "http://10.0.2.2:8001/api/v1/auth/github/callback"
    settings.email_token_pepper = SecretStr("synthetic-test-pepper-at-least-32-characters")
    response = client.post("/api/v1/auth/github/start")
    assert response.status_code == 200, response.text
    started = response.json()
    params = parse_qs(urlparse(started["authorization_url"]).query)
    assert params["code_challenge_method"] == ["S256"]
    assert params["scope"] == ["read:user"]
    complete = {
        "challenge_id": started["challenge_id"],
        "polling_secret": started["polling_secret"],
    }
    assert (
        client.post(
            "/api/v1/auth/github/complete",
            json={**complete, "polling_secret": "incorrect-secret-at-least-20-chars"},
        ).status_code
        == 400
    )
    assert client.post("/api/v1/auth/github/complete", json=complete).json()["status"] == "pending"
    calls = []
    monkeypatch.setattr(
        github_auth, "fetch_identity", lambda *args: calls.append(args[:2]) or {"id": "987654321"}
    )
    state = params["state"][0]
    assert (
        client.get(
            "/api/v1/auth/github/callback",
            params={"state": "forged-state", "code": "synthetic-code"},
        ).status_code
        == 400
    )
    assert not calls
    callback = client.get(
        "/api/v1/auth/github/callback", params={"state": state, "code": "synthetic-code"}
    )
    assert callback.status_code == 200, callback.text
    assert "no-store" in callback.headers["cache-control"]
    assert len(calls) == 1
    assert (
        client.get(
            "/api/v1/auth/github/callback", params={"state": state, "code": "synthetic-code"}
        ).status_code
        == 400
    )
    result = client.post("/api/v1/auth/github/complete", json=complete)
    assert result.status_code == 200, result.text
    assert result.json()["session"]["access_token"]
    assert client.post("/api/v1/auth/github/complete", json=complete).status_code == 400
    # Provider tokens never appear in the result.
    assert "github_token" not in result.text


def test_github_unconfigured_is_explicit(journey):
    client, _ = journey
    assert client.post("/api/v1/auth/github/start").status_code == 503


def test_callback_access_log_redacts_query():
    import logging

    from app.core.logging_filters import OAuthCallbackFilter

    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        "%s %s %s %s %s",
        ("client", "GET", "/api/v1/auth/github/callback?code=secret&state=secret", "1.1", 200),
        None,
    )
    OAuthCallbackFilter().filter(record)
    assert "secret" not in record.getMessage()


def test_member_profile_fields_search_dismissal_and_blocks(journey):
    client, members = journey
    owner, connection, outsider = members
    profile_path = "/api/v1/members/" + owner[0] + "/profile"
    response = client.put(
        "/api/v1/me/profile",
        headers=owner[1],
        json={
            "full_name": "Synthetic privacy subject",
            "headline": "Public engineering profile",
            "summary": "HiddenSummaryNeedle",
            "skills": ["PrivateSkillNeedle"],
            "location": "HiddenLocationNeedle",
            "visibility": "members",
        },
    )
    assert response.status_code == 200, response.text
    assert client.post("/api/v1/me/profile/confirm", headers=owner[1]).status_code == 200
    initial = client.get(profile_path, headers=outsider[1])
    assert initial.status_code == 200, initial.text
    assert "summary" not in initial.json()
    prefs = {"fields": {"summary": "connections", "skills": "private", "location": "private"}}
    assert client.put("/api/v1/me/profile-privacy", headers=owner[1], json=prefs).status_code == 200
    assert (
        client.get(profile_path, headers=connection[1]).json()["summary"] == "HiddenSummaryNeedle"
    )
    hidden = client.get(profile_path, headers=outsider[1]).json()
    assert "summary" not in hidden and "skills" not in hidden and "location" not in hidden
    assert "email" not in hidden and "provenance" not in hidden
    for params in (
        {"q": "HiddenSummaryNeedle"},
        {"skill": "PrivateSkillNeedle"},
        {"location": "HiddenLocationNeedle"},
    ):
        results = client.get("/api/v1/discover", headers=outsider[1], params=params)
        assert results.status_code == 200, results.text
        assert owner[0] not in [row["user_id"] for row in results.json()]
    assert owner[0] in [
        row["user_id"]
        for row in client.get(
            "/api/v1/discover", headers=connection[1], params={"q": "HiddenSummaryNeedle"}
        ).json()
    ]
    dismiss_path = "/api/v1/members/" + owner[0] + "/dismiss"
    assert client.put(dismiss_path, headers=outsider[1]).status_code == 200
    assert owner[0] not in [
        row["user_id"] for row in client.get("/api/v1/discover", headers=outsider[1]).json()
    ]
    assert client.delete(dismiss_path, headers=outsider[1]).status_code == 200
    assert owner[0] in [
        row["user_id"] for row in client.get("/api/v1/discover", headers=outsider[1]).json()
    ]
    assert (
        client.put(
            "/api/v1/me/profile-privacy", headers=owner[1], json={"fields": {"email": "members"}}
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/me/profile-privacy", headers=owner[1], json={"fields": {"summary": "everyone"}}
        ).status_code
        == 422
    )
    assert (
        client.post("/api/v1/members/" + owner[0] + "/block", headers=outsider[1]).status_code
        == 204
    )
    assert client.get(profile_path, headers=outsider[1]).status_code == 404


def test_hidden_name_is_masked_in_connections_and_chat(journey):
    client, members = journey
    owner, connection, _ = members
    client.put(
        "/api/v1/me/profile-privacy", headers=owner[1], json={"fields": {"full_name": "private"}}
    )
    connections = client.get("/api/v1/connections", headers=connection[1]).json()
    assert connections[0]["full_name"] == "Bridge member"
    client.post(
        "/api/v1/members/" + connection[0] + "/messages",
        headers=owner[1],
        json={"body": "Synthetic private name check"},
    )
    chats = client.get("/api/v1/conversations", headers=connection[1]).json()
    assert chats[0]["full_name"] == "Bridge member"


def test_private_cohort_invitation_moderation_and_transfer(journey):
    client, members = journey
    owner, guest, outsider = members
    created = client.post(
        "/api/v1/cohorts",
        headers=owner[1],
        json={
            "name": "Synthetic private cohort",
            "topic": "Test topic",
            "description": "Private cohort integration journey.",
            "visibility": "PRIVATE",
            "join_policy": "INVITE",
        },
    )
    assert created.status_code == 201, created.text
    cid = created.json()["id"]
    base = "/api/v1/cohorts/" + cid
    assert cid not in [
        row["id"] for row in client.get("/api/v1/cohorts", headers=outsider[1]).json()
    ]
    assert client.post(base + "/join", headers=guest[1]).status_code == 404
    assert client.get(base + "/members", headers=guest[1]).status_code == 403
    assert (
        client.post(
            base + "/members/" + guest[0], headers=owner[1], json={"action": "invite"}
        ).status_code
        == 200
    )
    invited = client.get("/api/v1/cohorts", headers=guest[1]).json()[0]
    assert invited["membership_status"] == "INVITED"
    assert client.get(base + "/posts", headers=guest[1]).status_code == 403
    assert client.post(base + "/join", headers=guest[1]).json()["status"] == "ACTIVE"
    assert len(client.get(base + "/members", headers=guest[1]).json()) == 2
    post = client.post(
        base + "/posts", headers=guest[1], json={"body": "Synthetic member discussion"}
    ).json()["id"]
    moderation = base + "/posts/" + post + "/moderate"
    assert (
        client.post(
            moderation, headers=guest[1], json={"action": "hide", "reason": "Synthetic review"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            moderation, headers=owner[1], json={"action": "hide", "reason": "Synthetic review"}
        ).status_code
        == 200
    )
    assert client.get(base + "/posts", headers=guest[1]).json() == []
    assert (
        client.get("/api/v1/cohort-posts/" + post + "/discussion", headers=guest[1]).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/cohort-posts/" + post + "/comments",
            headers=guest[1],
            json={"body": "Should fail"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            moderation, headers=owner[1], json={"action": "restore", "reason": "Review completed"}
        ).status_code
        == 200
    )
    assert len(client.get(base + "/posts", headers=guest[1]).json()) == 1
    assert client.get(base + "/moderation", headers=guest[1]).status_code == 403
    assert len(client.get(base + "/moderation", headers=owner[1]).json()) == 3
    assert client.post(base + "/leave", headers=owner[1]).status_code == 409
    assert (
        client.post(
            base + "/members/" + guest[0], headers=owner[1], json={"action": "transfer"}
        ).status_code
        == 200
    )
    assert client.post(base + "/leave", headers=owner[1]).status_code == 200
    assert client.get(base + "/posts", headers=owner[1]).status_code == 403


def test_approval_cohort_rejects_bypass_and_removed_rejoin(journey):
    client, members = journey
    owner, applicant, outsider = members
    created = client.post(
        "/api/v1/cohorts",
        headers=owner[1],
        json={
            "name": "Synthetic approval cohort",
            "topic": "Test topic",
            "description": "Join requests require moderator approval.",
            "join_policy": "APPROVAL",
        },
    )
    assert created.status_code == 201, created.text
    base = "/api/v1/cohorts/" + created.json()["id"]
    assert client.post(base + "/join", headers=applicant[1]).json()["status"] == "REQUESTED"
    assert client.get(base + "/posts", headers=applicant[1]).status_code == 403
    assert client.get(base + "/requests", headers=outsider[1]).status_code == 403
    assert (
        client.post(
            base + "/members/" + applicant[0], headers=outsider[1], json={"action": "approve"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            base + "/members/" + applicant[0], headers=owner[1], json={"action": "approve"}
        ).status_code
        == 200
    )
    assert client.get(base + "/posts", headers=applicant[1]).status_code == 200
    assert (
        client.post(
            base + "/members/" + applicant[0], headers=owner[1], json={"action": "remove"}
        ).status_code
        == 200
    )
    assert client.post(base + "/join", headers=applicant[1]).status_code == 404
    assert client.get(base + "/posts", headers=applicant[1]).status_code == 403
    assert (
        client.post(
            base + "/posts", headers=applicant[1], json={"body": "Must fail after removal"}
        ).status_code
        == 403
    )


def test_concurrent_cohort_joins_do_not_duplicate_membership(journey):
    from concurrent.futures import ThreadPoolExecutor

    client, members = journey
    owner, guest, _ = members
    created = client.post(
        "/api/v1/cohorts",
        headers=owner[1],
        json={
            "name": "Synthetic concurrent cohort",
            "topic": "Testing",
            "description": "Simultaneous join requests remain a single membership.",
        },
    )
    assert created.status_code == 201, created.text
    base = "/api/v1/cohorts/" + created.json()["id"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(
            pool.map(lambda _: client.post(base + "/join", headers=guest[1]), range(4))
        )
    assert all(response.status_code == 200 for response in responses)
    roster = client.get(base + "/members", headers=owner[1]).json()
    assert len(roster) == 2
    assert sum(row["user_id"] == guest[0] for row in roster) == 1


def test_content_reports_and_comment_moderation(journey):
    client, members = journey
    owner, guest, outsider = members
    base = (
        "/api/v1/cohorts/"
        + client.post(
            "/api/v1/cohorts",
            headers=owner[1],
            json={
                "name": "Safety test cohort",
                "topic": "Testing",
                "description": "Synthetic content safety checks.",
            },
        ).json()["id"]
    )
    assert client.post(base + "/join", headers=guest[1]).status_code == 200
    post = client.post(
        base + "/posts", headers=owner[1], json={"body": "Synthetic post evidence"}
    ).json()["id"]
    comment = client.post(
        "/api/v1/cohort-posts/" + post + "/comments",
        headers=guest[1],
        json={"body": "Synthetic comment evidence"},
    ).json()["id"]
    report = {"source_type": "COHORT_COMMENT", "source_id": comment, "reason": "SPAM"}
    assert client.post("/api/v1/reports", headers=outsider[1], json=report).status_code == 404
    assert client.post("/api/v1/reports", headers=guest[1], json=report).status_code == 422
    result = client.post("/api/v1/reports", headers=owner[1], json=report)
    assert result.status_code == 201, result.text
    assert client.get("/api/v1/moderation/reports", headers=owner[1]).status_code == 403
    endpoint = base + "/comments/" + comment + "/moderate"
    action = {"action": "hide", "reason": "Synthetic moderation check"}
    assert client.post(endpoint, headers=guest[1], json=action).status_code == 403
    assert client.post(endpoint, headers=owner[1], json=action).status_code == 200
    discussion = "/api/v1/cohort-posts/" + post + "/discussion"
    assert client.get(discussion, headers=guest[1]).json()["comments"] == []
    assert client.post("/api/v1/reports", headers=owner[1], json=report).status_code == 404
    action["action"] = "restore"
    assert client.post(endpoint, headers=owner[1], json=action).status_code == 200
    assert len(client.get(discussion, headers=guest[1]).json()["comments"]) == 1
    audit = client.get(base + "/moderation", headers=owner[1]).json()
    assert {r["action"] for r in audit} == {"comment_hide", "comment_restore"}

    async def inspect_report():
        from app.models import MemberReport, ModerationReviewer

        async with client.app.state.session_factory() as session:
            row = await session.get(MemberReport, __import__("uuid").UUID(result.json()["id"]))
            assert str(row.reported_id) == guest[0]
            assert row.evidence["body"] == "Synthetic comment evidence"
            session.add(ModerationReviewer(user_id=__import__("uuid").UUID(outsider[0])))
            await session.commit()

    client.portal.call(inspect_report)
    queue = client.get("/api/v1/moderation/reports", headers=outsider[1]).json()
    assert queue[0]["source_id"] == comment
    assert queue[0]["evidence"]["body"] == "Synthetic comment evidence"


def test_two_way_blocks_filter_shared_cohort_content(journey):
    client, members = journey
    owner, guest, neutral = members
    base = (
        "/api/v1/cohorts/"
        + client.post(
            "/api/v1/cohorts",
            headers=owner[1],
            json={
                "name": "Shared block test",
                "topic": "Testing",
                "description": "Synthetic shared content block checks.",
            },
        ).json()["id"]
    )
    for member in (guest, neutral):
        assert client.post(base + "/join", headers=member[1]).status_code == 200
    post = client.post(base + "/posts", headers=owner[1], json={"body": "Owner post"}).json()["id"]
    neutral_post = client.post(
        base + "/posts", headers=neutral[1], json={"body": "Neutral post"}
    ).json()["id"]
    client.post(
        "/api/v1/cohort-posts/" + neutral_post + "/comments",
        headers=owner[1],
        json={"body": "Owner comment"},
    )
    assert (
        client.post("/api/v1/members/" + owner[0] + "/block", headers=guest[1]).status_code == 204
    )
    assert {p["id"] for p in client.get(base + "/posts", headers=guest[1]).json()} == {neutral_post}
    assert (
        client.get("/api/v1/cohort-posts/" + post + "/discussion", headers=guest[1]).status_code
        == 404
    )
    assert (
        client.get("/api/v1/cohort-posts/" + neutral_post + "/discussion", headers=guest[1]).json()[
            "comments"
        ]
        == []
    )
    assert len(client.get(base + "/posts", headers=neutral[1]).json()) == 2
    client.post(base + "/posts", headers=guest[1], json={"body": "Guest post"})
    assert len(client.get(base + "/posts", headers=owner[1]).json()) == 2


def test_private_pod_reporting_blocks_and_report_rate_limit(journey):
    client, members = journey
    owner, guest, outsider = members
    base = (
        "/api/v1/pods/"
        + client.post(
            "/api/v1/pods",
            headers=owner[1],
            json={"name": "Safety Pod", "goal": "Synthetic private content safety checks"},
        ).json()["id"]
    )
    invitation = client.post(base + "/invitations/" + guest[0], headers=owner[1]).json()["id"]
    assert (
        client.post(
            "/api/v1/pod-invitations/" + invitation + "/decision",
            headers=guest[1],
            json={"decision": "ACCEPTED"},
        ).status_code
        == 200
    )
    message = client.post(
        base + "/messages", headers=owner[1], json={"body": "Synthetic private message"}
    ).json()["id"]
    resource = client.post(
        base + "/resources",
        headers=owner[1],
        json={"title": "Synthetic resource", "url": "https://example.com/test"},
    ).json()["id"]
    for kind, identifier in (("POD_MESSAGE", message), ("POD_RESOURCE", resource)):
        report = {"source_type": kind, "source_id": identifier, "reason": "SPAM"}
        assert client.post("/api/v1/reports", headers=outsider[1], json=report).status_code == 404
        assert client.post("/api/v1/reports", headers=owner[1], json=report).status_code == 422
        assert client.post("/api/v1/reports", headers=guest[1], json=report).status_code == 201
    for _ in range(3):
        assert client.post("/api/v1/reports", headers=guest[1], json=report).status_code == 200
    assert client.post("/api/v1/reports", headers=guest[1], json=report).status_code == 429
    assert (
        client.post("/api/v1/members/" + owner[0] + "/block", headers=guest[1]).status_code == 204
    )
    assert client.get(base + "/messages", headers=guest[1]).json() == []
    assert client.get(base + "/resources", headers=guest[1]).json() == []
    client.post(base + "/messages", headers=guest[1], json={"body": "Synthetic reverse direction"})
    assert len(client.get(base + "/messages", headers=owner[1]).json()) == 1


def test_message_and_referral_reports_restrict_evidence_to_participants(journey):
    client, members = journey
    sender, recipient, outsider = members
    message = client.post(
        "/api/v1/members/" + recipient[0] + "/messages",
        headers=sender[1],
        json={"body": "Synthetic private evidence"},
    )
    assert message.status_code == 201, message.text
    referral = client.post(
        "/api/v1/referrals",
        headers=sender[1],
        json={
            "recipient_id": recipient[0],
            "company": "Synthetic company",
            "role": "Synthetic role",
            "message": "Synthetic referral evidence for safety testing.",
        },
    )
    assert referral.status_code == 201, referral.text
    for kind, identifier in (
        ("DIRECT_MESSAGE", message.json()["id"]),
        ("REFERRAL", referral.json()["id"]),
    ):
        report = {
            "source_type": kind,
            "source_id": identifier,
            "reason": "HARASSMENT",
            "details": "Synthetic report",
        }
        assert client.post("/api/v1/reports", headers=outsider[1], json=report).status_code == 404
        assert client.post("/api/v1/reports", headers=sender[1], json=report).status_code == 422
        submitted = client.post("/api/v1/reports", headers=recipient[1], json=report)
        assert submitted.status_code == 201, submitted.text
        assert "evidence" not in submitted.json()
    assert (
        client.post("/api/v1/members/" + sender[0] + "/block", headers=recipient[1]).status_code
        == 204
    )
    assert client.post("/api/v1/reports", headers=recipient[1], json=report).status_code == 404


def test_reviewer_access_conflicts_and_single_audited_decision(journey):
    from uuid import UUID

    from app.models import ModerationDecision, ModerationReviewer
    from sqlalchemy import select

    client, members = journey
    sender, reporter, reviewer = members
    assert client.get("/api/v1/moderation/access", headers=reporter[1]).json() == {
        "reviewer": False
    }
    message = client.post(
        "/api/v1/members/" + reporter[0] + "/messages",
        headers=sender[1],
        json={"body": "Synthetic reviewer evidence"},
    ).json()["id"]
    report = client.post(
        "/api/v1/reports",
        headers=reporter[1],
        json={"source_type": "DIRECT_MESSAGE", "source_id": message, "reason": "SPAM"},
    ).json()["id"]
    endpoint = "/api/v1/moderation/reports/" + report + "/decision"
    decision = {"outcome": "DISMISSED", "note": "Synthetic review completed"}
    assert client.get("/api/v1/moderation/reports", headers=reporter[1]).status_code == 403
    assert client.post(endpoint, headers=reporter[1], json=decision).status_code == 403

    async def grant():
        async with client.app.state.session_factory() as session:
            for user in (reporter, reviewer):
                session.add(ModerationReviewer(user_id=UUID(user[0])))
            await session.commit()

    client.portal.call(grant)
    assert client.get("/api/v1/moderation/access", headers=reviewer[1]).json() == {"reviewer": True}
    assert (
        client.get("/api/v1/moderation/reports", headers=reporter[1]).json()[0]["can_review"]
        is False
    )
    assert (
        client.get("/api/v1/moderation/reports", headers=reviewer[1]).json()[0]["can_review"]
        is True
    )
    assert client.post(endpoint, headers=reporter[1], json=decision).status_code == 403
    assert (
        client.post(
            endpoint, headers=reviewer[1], json={"outcome": "DISMISSED", "note": "     "}
        ).status_code
        == 422
    )
    assert client.post(endpoint, headers=reviewer[1], json=decision).status_code == 200
    assert client.post(endpoint, headers=reviewer[1], json=decision).status_code == 404
    assert client.get("/api/v1/moderation/reports", headers=reviewer[1]).json() == []

    async def audit():
        async with client.app.state.session_factory() as session:
            rows = list(
                await session.scalars(
                    select(ModerationDecision).where(ModerationDecision.report_id == UUID(report))
                )
            )
            assert len(rows) == 1
            assert str(rows[0].reviewer_id) == reviewer[0]
            assert rows[0].note == decision["note"]

    client.portal.call(audit)


def test_local_demo_refresh_preserves_demo_routing_flags(journey, monkeypatch):
    client, members = journey
    monkeypatch.setenv("DEV_AUTH_BYPASS_ENABLED", "true")
    monkeypatch.setenv("ENVIRONMENT", "dev")
    get_settings.cache_clear()
    created = client.post("/api/v1/auth/dev/session")
    assert created.status_code == 200, created.text
    assert created.json()["local_demo"] is True
    refreshed = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": created.json()["refresh_token"]}
    )
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["onboarding_complete"] is True
    assert refreshed.json()["local_demo"] is True
    monkeypatch.setenv("DEV_AUTH_BYPASS_ENABLED", "false")
    get_settings.cache_clear()
    assert client.post("/api/v1/auth/dev/session").status_code == 404
    refreshed_again = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refreshed.json()["refresh_token"]}
    )
    assert refreshed_again.json()["local_demo"] is False
    assert refreshed_again.json()["onboarding_complete"] is False


@pytest.mark.parametrize("outcome", ["ESCALATED", "SUSPENDED"])
def test_reviewer_escalation_and_suspension_effects(journey, outcome):
    from uuid import UUID

    from app.models import ModerationReviewer

    client, members = journey
    sender, reporter, reviewer = members
    message = client.post(
        "/api/v1/members/" + reporter[0] + "/messages",
        headers=sender[1],
        json={"body": "Synthetic outcome check"},
    ).json()["id"]
    report = client.post(
        "/api/v1/reports",
        headers=reporter[1],
        json={"source_type": "DIRECT_MESSAGE", "source_id": message, "reason": "SPAM"},
    ).json()["id"]

    async def grant():
        async with client.app.state.session_factory() as session:
            session.add(ModerationReviewer(user_id=UUID(reviewer[0])))
            await session.commit()

    client.portal.call(grant)
    decision = client.post(
        "/api/v1/moderation/reports/" + report + "/decision",
        headers=reviewer[1],
        json={"outcome": outcome, "note": "Synthetic outcome verification"},
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["status"] == outcome
    assert client.get("/api/v1/auth/me", headers=sender[1]).status_code == (
        401 if outcome == "SUSPENDED" else 200
    )
    assert client.get("/api/v1/auth/me", headers=reporter[1]).status_code == 200


def test_concurrent_report_deduplication_and_profile_compatibility(journey):
    from concurrent.futures import ThreadPoolExecutor

    client, members = journey
    sender, reporter, reviewer = members
    message = client.post(
        "/api/v1/members/" + reporter[0] + "/messages",
        headers=sender[1],
        json={"body": "Synthetic duplicate check"},
    ).json()["id"]
    body = {
        "source_type": "DIRECT_MESSAGE",
        "source_id": message,
        "reason": "SPAM",
        "details": "Original evidence",
    }
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(
            pool.map(
                lambda _: client.post("/api/v1/reports", headers=reporter[1], json=body), range(4)
            )
        )
    assert sorted(r.status_code for r in responses) == [200, 200, 200, 201]
    assert len({r.json()["id"] for r in responses}) == 1
    first = client.post(
        "/api/v1/members/" + reporter[0] + "/reports", headers=sender[1], json={"reason": "SPAM"}
    )
    duplicate = client.post(
        "/api/v1/members/" + reporter[0] + "/reports",
        headers=sender[1],
        json={"reason": "HARASSMENT"},
    )
    assert first.status_code == 201
    assert duplicate.status_code == 200
    assert first.json()["id"] == duplicate.json()["id"]

    from uuid import UUID

    from app.models import ModerationReviewer

    async def grant():
        async with client.app.state.session_factory() as session:
            session.add(ModerationReviewer(user_id=UUID(reviewer[0])))
            await session.commit()

    client.portal.call(grant)
    original = responses[0].json()["id"]
    assert (
        client.post(
            "/api/v1/moderation/reports/" + original + "/decision",
            headers=reviewer[1],
            json={"outcome": "DISMISSED", "note": "Synthetic resolved report"},
        ).status_code
        == 200
    )
    renewed = client.post("/api/v1/reports", headers=reporter[1], json=body)
    assert renewed.status_code == 201
    assert renewed.json()["id"] != original


def test_report_history_cursor_pages_and_escalation_resolution(journey):
    from uuid import UUID

    from app.models import MemberReport, ModerationReviewer

    client, members = journey
    sender, reporter, reviewer = members

    async def seed():
        async with client.app.state.session_factory() as session:
            session.add(ModerationReviewer(user_id=UUID(reviewer[0])))
            for _ in range(7):
                session.add(
                    MemberReport(
                        reporter_id=UUID(reporter[0]),
                        reported_id=UUID(sender[0]),
                        source_type="DIRECT_MESSAGE",
                        source_id=uuid4(),
                        reason="SPAM",
                        created_at=datetime(2027, 1, 1, tzinfo=UTC),
                    )
                )
            await session.commit()

    client.portal.call(seed)
    path = "/api/v1/moderation/reports/page"
    assert client.get(path, headers=reporter[1]).status_code == 403
    assert client.get(path, headers=reviewer[1], params={"cursor": "invalid"}).status_code == 422
    assert client.get(path, headers=reviewer[1], params={"limit": 51}).status_code == 422
    ids, cursor = [], None
    while True:
        page = client.get(
            path, headers=reviewer[1], params={"limit": 2, **({"cursor": cursor} if cursor else {})}
        ).json()
        ids.extend(row["id"] for row in page["items"])
        cursor = page["next_cursor"]
        if not cursor:
            break
        assert (
            client.get(
                path, headers=reviewer[1], params={"view": "HISTORY", "cursor": cursor}
            ).status_code
            == 422
        )
    assert len(ids) == len(set(ids)) == 7
    assert ids == sorted(ids, reverse=True)
    endpoint = "/api/v1/moderation/reports/" + ids[0] + "/decision"
    assert (
        client.post(
            endpoint,
            headers=reviewer[1],
            json={"outcome": "ESCALATED", "note": "Needs a second review"},
        ).status_code
        == 200
    )
    escalated = client.get(path, headers=reviewer[1], params={"view": "ESCALATED"}).json()["items"]
    assert [r["id"] for r in escalated] == [ids[0]]
    assert (
        client.post(
            endpoint,
            headers=reviewer[1],
            json={"outcome": "ESCALATED", "note": "Repeated escalation"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            endpoint,
            headers=reviewer[1],
            json={"outcome": "DISMISSED", "note": "Escalation resolved"},
        ).status_code
        == 200
    )
    history = client.get(path, headers=reviewer[1], params={"view": "HISTORY"}).json()["items"]
    assert history[0]["can_review"] is False
    assert [d["outcome"] for d in history[0]["decisions"]] == ["ESCALATED", "DISMISSED"]
    report_again = client.post(
        "/api/v1/members/" + reporter[0] + "/reports", headers=sender[1], json={"reason": "SPAM"}
    )
    assert report_again.status_code == 201


@pytest.mark.parametrize(
    "content,filename",
    [
        (b"%PDF-1.4\nSynthetic PDF evidence", "synthetic.pdf"),
        (b"\x89PNG\r\n\x1a\nSynthetic PNG evidence", "synthetic.png"),
    ],
)
def test_attachment_evidence_snapshot_access_and_audit(journey, content, filename):
    from uuid import UUID

    from app.models import ChatAttachment, ModerationReviewer, ReportEvidenceAccess
    from sqlalchemy import select

    client, members = journey
    sender, reporter, reviewer = members
    client.post(
        "/api/v1/members/" + reporter[0] + "/messages",
        headers=sender[1],
        json={"body": "Synthetic evidence setup"},
    )
    conversation = client.get("/api/v1/conversations", headers=sender[1]).json()[0]["id"]
    upload = client.post(
        "/api/v1/conversations/" + conversation + "/attachments",
        headers={**sender[1], "Content-Type": "application/octet-stream"},
        params={"name": filename},
        content=content,
    )
    assert upload.status_code == 201, upload.text
    message = client.post(
        "/api/v1/members/" + reporter[0] + "/messages",
        headers=sender[1],
        json={"body": "Synthetic attachment evidence", "attachment_id": upload.json()["id"]},
    ).json()["id"]
    body = {"source_type": "DIRECT_MESSAGE", "source_id": message, "reason": "SPAM"}
    report = client.post("/api/v1/reports", headers=reporter[1], json=body).json()["id"]
    endpoint = "/api/v1/moderation/reports/" + report + "/attachment"
    assert client.get(endpoint, headers=reviewer[1]).status_code == 403

    async def grant_and_remove_original():
        async with client.app.state.session_factory() as session:
            for user in (reporter, reviewer):
                session.add(ModerationReviewer(user_id=UUID(user[0])))
            original = await session.get(ChatAttachment, UUID(upload.json()["id"]))
            await session.delete(original)
            await session.commit()

    client.portal.call(grant_and_remove_original)
    assert client.get(endpoint, headers=reporter[1]).status_code == 403
    evidence = client.get(endpoint, headers=reviewer[1])
    assert evidence.status_code == 200, evidence.text
    assert evidence.content == content
    assert evidence.headers["cache-control"] == "no-store"
    assert evidence.headers["x-content-type-options"] == "nosniff"
    page_response = client.get("/api/v1/moderation/reports/page", headers=reviewer[1])
    assert page_response.headers["cache-control"] == "no-store"
    page = page_response.json()["items"][0]
    assert page["attachment"]["name"] == filename

    assert (
        client.post(
            "/api/v1/moderation/reports/" + report + "/decision",
            headers=reviewer[1],
            json={"outcome": "DISMISSED", "note": "Synthetic historical evidence check"},
        ).status_code
        == 200
    )
    assert client.get(endpoint, headers=reviewer[1]).content == content
    assert (
        client.get(
            "/api/v1/moderation/reports/" + str(uuid4()) + "/attachment", headers=reviewer[1]
        ).status_code
        == 404
    )

    async def inspect_and_revoke():
        async with client.app.state.session_factory() as session:
            audit = list(
                await session.scalars(
                    select(ReportEvidenceAccess).where(
                        ReportEvidenceAccess.report_id == UUID(report)
                    )
                )
            )
            assert len(audit) == 2
            assert str(audit[0].reviewer_id) == reviewer[0]
            await session.delete(await session.get(ModerationReviewer, UUID(reviewer[0])))
            await session.commit()

    client.portal.call(inspect_and_revoke)
    assert client.get(endpoint, headers=reviewer[1]).status_code == 403
