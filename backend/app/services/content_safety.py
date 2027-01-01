"""Two-way block exclusions shared by group content queries."""

from uuid import UUID

from app.models import MemberBlock
from sqlalchemy import select, union
from sqlalchemy.sql import CompoundSelect


def blocked_users(viewer: UUID) -> CompoundSelect[tuple[UUID]]:
    return union(
        select(MemberBlock.blocked_id).where(MemberBlock.blocker_id == viewer),
        select(MemberBlock.blocker_id).where(MemberBlock.blocked_id == viewer),
    )
