"""Run with PYTHONPATH=backend python -m app.services.export_worker."""

import asyncio
from datetime import UTC, datetime, timedelta

from app.db import create_engine, create_session_factory
from app.models import BridgeUser, PersonalDataExport, Profile, ProfileFieldProvenance
from sqlalchemy import select, update


async def process_one() -> bool:
    engine = create_engine()
    try:
        async with create_session_factory(engine)() as session:
            row = await session.scalar(
                select(PersonalDataExport)
                .where(PersonalDataExport.status == "QUEUED")
                .order_by(PersonalDataExport.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if row is None:
                await session.execute(
                    update(PersonalDataExport)
                    .where(
                        PersonalDataExport.expires_at <= datetime.now(UTC),
                        PersonalDataExport.status == "READY",
                    )
                    .values(status="EXPIRED", payload=None, download_hash=None)
                )
                await session.commit()
                return False
            user = await session.get(BridgeUser, row.user_id)
            profile = await session.get(Profile, row.user_id)
            sources = await session.scalars(
                select(ProfileFieldProvenance).where(ProfileFieldProvenance.user_id == row.user_id)
            )
            fields = (
                "full_name",
                "headline",
                "current_role",
                "current_company",
                "summary",
                "years_experience",
                "location",
                "timezone",
                "work_history",
                "education",
                "skills",
                "projects",
                "achievements",
                "certifications",
                "portfolio_links",
                "visibility",
                "score_visibility",
            )
            row.payload = {
                "account": {"email": user.email if user else None},
                "profile": {field: getattr(profile, field) for field in fields} if profile else {},
                "provenance": [
                    {"field": s.field_key, "source": s.source_type, "confirmed": s.user_confirmed}
                    for s in sources
                ],
            }
            row.status = "READY"
            row.expires_at = datetime.now(UTC) + timedelta(hours=24)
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
