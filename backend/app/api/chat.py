"""Durable direct chat with authenticated live snapshots and bounded private files."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import AuthenticatedMember, get_authenticated_member
from app.api.member_profiles import visible_fields
from app.api.social_spaces import _ensure_connection
from app.core.tokens import sha256_hex
from app.db import get_session
from app.models import (
    BridgeNotification,
    BridgeUser,
    ChatAttachment,
    ChatReadState,
    DirectConversation,
    DirectMessage,
    Profile,
    RateLimitBucket,
    UserSession,
)

router = APIRouter(tags=["Chat"])
MAX_FILE = 2 * 1024 * 1024


async def access(session: AsyncSession, conversation_id: UUID, user_id: UUID) -> DirectConversation:
    row = await session.get(DirectConversation, conversation_id)
    if row is None or user_id not in (row.member_low_id, row.member_high_id):
        raise HTTPException(404, detail="Conversation unavailable")
    peer = row.member_high_id if row.member_low_id == user_id else row.member_low_id
    await _ensure_connection(session, user_id, peer)
    return row


async def throttle(session: AsyncSession, user_id: UUID, action: str, maximum: int) -> None:
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    key = sha256_hex(f"{user_id}:{now.isoformat()}")
    count = await session.scalar(
        insert(RateLimitBucket)
        .values(id=uuid4(), action=action, bucket_key=key, window_started_at=now, request_count=1)
        .on_conflict_do_update(
            index_elements=[RateLimitBucket.action, RateLimitBucket.bucket_key],
            set_={"request_count": RateLimitBucket.request_count + 1},
        )
        .returning(RateLimitBucket.request_count)
    )
    await session.commit()
    if count and count > maximum:
        raise HTTPException(
            429,
            detail={
                "code": "chat_rate_limited",
                "message": "Too many requests. Try again in a minute.",
            },
            headers={"Retry-After": "60"},
        )


class MessageCreate(BaseModel):
    body: str = Field(default="", max_length=4000)
    attachment_id: UUID | None = None

    @model_validator(mode="after")
    def nonempty(self) -> "MessageCreate":
        self.body = self.body.strip()
        if not self.body and not self.attachment_id:
            raise ValueError("A message or attachment is required")
        return self


class ReadBody(BaseModel):
    message_id: UUID


async def message_payload(
    session: AsyncSession, row: DirectMessage, peer_read: datetime | None = None
) -> dict:
    attachment = await session.get(ChatAttachment, row.attachment_id) if row.attachment_id else None
    return {
        "id": row.id,
        "sender_id": row.sender_id,
        "body": row.body,
        "created_at": row.created_at,
        "read": bool(peer_read and row.created_at <= peer_read),
        "attachment": {
            "id": attachment.id,
            "name": attachment.name,
            "content_type": attachment.content_type,
            "size": len(attachment.data),
        }
        if attachment
        else None,
    }


@router.get("/conversations")
async def conversations(
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    rows = await session.scalars(
        select(DirectConversation).where(
            or_(
                DirectConversation.member_low_id == member.user.id,
                DirectConversation.member_high_id == member.user.id,
            )
        )
    )
    output = []
    for row in rows:
        try:
            await access(session, row.id, member.user.id)
        except HTTPException:
            continue
        peer_id = row.member_high_id if row.member_low_id == member.user.id else row.member_low_id
        peer = await session.get(Profile, peer_id)
        fields = await visible_fields(session, peer_id, member.user.id)
        last = await session.scalar(
            select(DirectMessage)
            .where(DirectMessage.conversation_id == row.id)
            .order_by(DirectMessage.created_at.desc())
            .limit(1)
        )
        read = await session.scalar(
            select(ChatReadState.read_through).where(
                ChatReadState.conversation_id == row.id, ChatReadState.user_id == member.user.id
            )
        )
        query = (
            select(func.count())
            .select_from(DirectMessage)
            .where(
                DirectMessage.conversation_id == row.id, DirectMessage.sender_id != member.user.id
            )
        )
        if read:
            query = query.where(DirectMessage.created_at > read)
        output.append(
            {
                "id": row.id,
                "member_id": peer_id,
                "full_name": (peer.full_name or "Bridge member")
                if peer and "full_name" in fields
                else "Bridge member",
                "last_message": (last.body or "Attachment") if last else None,
                "unread_count": await session.scalar(query) or 0,
            }
        )
    return output


@router.get("/conversations/{conversation_id}/messages")
async def messages(
    conversation_id: UUID,
    before: datetime | None = None,
    limit: int = Query(100, ge=1, le=100),
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    await access(session, conversation_id, member.user.id)
    query = select(DirectMessage).where(DirectMessage.conversation_id == conversation_id)
    if before:
        query = query.where(DirectMessage.created_at < before)
    rows = list(await session.scalars(query.order_by(DirectMessage.created_at.desc()).limit(limit)))
    peer_read = await session.scalar(
        select(ChatReadState.read_through).where(
            ChatReadState.conversation_id == conversation_id,
            ChatReadState.user_id != member.user.id,
        )
    )
    return [
        await message_payload(session, row, peer_read if row.sender_id == member.user.id else None)
        for row in reversed(rows)
    ]


@router.post("/conversations/{conversation_id}/read")
async def mark_read(
    conversation_id: UUID,
    body: ReadBody,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await access(session, conversation_id, member.user.id)
    message = await session.get(DirectMessage, body.message_id)
    if not message or message.conversation_id != conversation_id:
        raise HTTPException(404, detail="Message unavailable")
    await session.execute(
        insert(ChatReadState)
        .values(
            id=uuid4(),
            conversation_id=conversation_id,
            user_id=member.user.id,
            read_through=message.created_at,
        )
        .on_conflict_do_update(
            index_elements=[ChatReadState.conversation_id, ChatReadState.user_id],
            set_={"read_through": func.greatest(ChatReadState.read_through, message.created_at)},
        )
    )
    await session.commit()
    return {"status": "read"}


@router.post("/members/{peer_id}/messages", status_code=201)
async def send(
    peer_id: UUID,
    body: MessageCreate,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await _ensure_connection(session, member.user.id, peer_id)
    await throttle(session, member.user.id, "chat_send", 30)
    await session.execute(
        select(BridgeUser.id)
        .where(BridgeUser.id.in_([member.user.id, peer_id]))
        .order_by(BridgeUser.id)
        .with_for_update()
    )
    low, high = sorted((member.user.id, peer_id))
    conversation = await session.scalar(
        select(DirectConversation).where(
            DirectConversation.member_low_id == low, DirectConversation.member_high_id == high
        )
    )
    if not conversation:
        conversation = DirectConversation(id=uuid4(), member_low_id=low, member_high_id=high)
        session.add(conversation)
        await session.flush()
    if body.attachment_id:
        attachment = await session.get(ChatAttachment, body.attachment_id, with_for_update=True)
        used = await session.scalar(
            select(DirectMessage.id).where(DirectMessage.attachment_id == body.attachment_id)
        )
        if (
            not attachment
            or attachment.owner_id != member.user.id
            or attachment.conversation_id != conversation.id
            or used
        ):
            raise HTTPException(404, detail="Attachment unavailable")
    row = DirectMessage(
        id=uuid4(),
        conversation_id=conversation.id,
        sender_id=member.user.id,
        body=body.body,
        attachment_id=body.attachment_id,
    )
    session.add(row)
    session.add(
        BridgeNotification(
            user_id=peer_id,
            kind="DIRECT_MESSAGE",
            title="New Bridge Chat message",
            body="You received a new message.",
            payload={"conversation_id": str(conversation.id)},
        )
    )
    await session.commit()
    return await message_payload(session, row)


@router.post("/conversations/{conversation_id}/attachments", status_code=201)
async def upload(
    conversation_id: UUID,
    request: Request,
    name: str = Query(max_length=160),
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> dict:
    await access(session, conversation_id, member.user.id)
    await throttle(session, member.user.id, "chat_upload", 5)
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_FILE:
            raise HTTPException(413, detail="Maximum attachment size is 2 MiB")
        data.extend(chunk)
    raw = bytes(data)
    kind = (
        "image/png"
        if raw.startswith(b"\x89PNG\r\n\x1a\n")
        else "image/jpeg"
        if raw.startswith(b"\xff\xd8\xff")
        else "application/pdf"
        if raw.startswith(b"%PDF-")
        else None
    )
    if not kind:
        raise HTTPException(415, detail="Only PNG, JPEG and PDF files are supported")
    row = ChatAttachment(
        id=uuid4(),
        conversation_id=conversation_id,
        owner_id=member.user.id,
        name=name.replace("/", "_").replace("\\", "_").strip() or "attachment",
        content_type=kind,
        data=raw,
    )
    session.add(row)
    await session.commit()
    return {"id": row.id, "name": row.name, "content_type": kind, "size": len(raw)}


@router.get("/attachments/{attachment_id}")
async def download(
    attachment_id: UUID,
    member: AuthenticatedMember = Depends(get_authenticated_member),
    session: AsyncSession = Depends(get_session),
) -> Response:
    row = await session.get(ChatAttachment, attachment_id)
    if not row:
        raise HTTPException(404)
    await access(session, row.conversation_id, member.user.id)
    linked = await session.scalar(
        select(DirectMessage.id).where(DirectMessage.attachment_id == row.id)
    )
    if not linked and row.owner_id != member.user.id:
        raise HTTPException(404)
    return Response(
        row.data,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": "attachment",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.websocket("/chat/live")
async def live(socket: WebSocket) -> None:
    token = socket.headers.get("authorization", "").removeprefix("Bearer ")
    await socket.accept()
    previous = None
    try:
        for _ in range(900):
            async with socket.app.state.session_factory() as session:
                auth = await session.scalar(
                    select(UserSession).where(
                        UserSession.access_token_hash == sha256_hex(token),
                        UserSession.revoked_at.is_(None),
                        UserSession.access_expires_at > datetime.now(UTC),
                    )
                )
                user = await session.get(BridgeUser, auth.user_id) if auth else None
                if not auth or not user or user.account_status != "active":
                    await socket.close(code=4401)
                    return
                member = AuthenticatedMember(user=user, session=auth)
                snapshot = await conversations(member, session)
                # Read and message changes trigger a durable REST resync on every device.
                ids = [UUID(str(c["id"])) for c in snapshot]
                newest = await session.scalar(
                    select(func.max(DirectMessage.created_at)).where(
                        DirectMessage.conversation_id.in_(ids)
                    )
                )
                reads = list(
                    await session.execute(
                        select(ChatReadState.user_id, ChatReadState.read_through)
                        .where(ChatReadState.conversation_id.in_(ids))
                        .order_by(ChatReadState.id)
                    )
                )
                signature = repr((snapshot, newest, reads))
                if signature != previous:
                    await socket.send_json(
                        {"type": "sync", "conversations": jsonable_encoder(snapshot)}
                    )
                    previous = signature
                else:
                    await socket.send_json({"type": "heartbeat"})
            await asyncio.sleep(1)
        await socket.close(code=1000)
    except (WebSocketDisconnect, RuntimeError, OSError):
        return
