"""Grant or revoke reviewer access using an authorized database operator account."""

import argparse
import asyncio
from uuid import UUID

from app.db import create_engine, create_session_factory
from app.models import BridgeUser, ModerationReviewer
from sqlalchemy import delete


async def main(user_id: UUID, revoke: bool) -> None:
    engine = create_engine()
    try:
        async with create_session_factory(engine)() as session:
            user = await session.get(BridgeUser, user_id)
            if not user or user.account_status != "active":
                raise SystemExit("An active Bridge account is required.")
            if revoke:
                await session.execute(
                    delete(ModerationReviewer).where(ModerationReviewer.user_id == user_id)
                )
            elif not await session.get(ModerationReviewer, user_id):
                session.add(ModerationReviewer(user_id=user_id))
            await session.commit()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("user_id", type=UUID)
    parser.add_argument("--revoke", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.user_id, args.revoke))
