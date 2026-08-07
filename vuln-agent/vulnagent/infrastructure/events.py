from __future__ import annotations

from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy import func, select

from vulnagent.config import get_settings
from vulnagent.infrastructure.models import EventOutbox


async def emit_event(db, project_id: int, run_id: str | None, event_type: str, payload: dict) -> EventOutbox:
    current = await db.scalar(select(func.max(EventOutbox.event_seq)).where(EventOutbox.project_id == project_id))
    event = EventOutbox(project_id=project_id, run_id=run_id, event_seq=(current or 0) + 1,
                        event_type=event_type, payload_json=payload)
    db.add(event)
    await db.flush()
    return event


async def publish_pending(project_id: int) -> None:
    from vulnagent.infrastructure.database import SessionLocal

    try:
        redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
        async with SessionLocal() as db:
            rows = (await db.scalars(select(EventOutbox).where(
                EventOutbox.project_id == project_id, EventOutbox.published_at.is_(None)
            ).order_by(EventOutbox.event_seq))).all()
            for row in rows:
                await redis.xadd(f"project-events:{project_id}", {
                    "event_id": row.id, "event_seq": row.event_seq, "event_type": row.event_type,
                }, maxlen=2000, approximate=True)
                row.published_at = datetime.now(UTC)
            await db.commit()
        await redis.aclose()
    except Exception:
        return
