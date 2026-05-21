"""CRUD-функции верхнего уровня. Каждая принимает AsyncSession явно
(чтобы pipeline мог управлять транзакциями).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RawEvent, Signal, Source


async def get_source_by_name(session: AsyncSession, name: str) -> Source | None:
    result = await session.execute(select(Source).where(Source.name == name))
    return result.scalar_one_or_none()


async def upsert_source(
    session: AsyncSession,
    name: str,
    source_type: str,
    config_json: dict[str, Any],
    enabled: bool = True,
) -> Source:
    """Создать источник если его ещё нет, иначе обновить config_json/enabled."""
    existing = await get_source_by_name(session, name)
    if existing is None:
        new = Source(
            name=name,
            source_type=source_type,
            config_json=config_json,
            enabled=enabled,
        )
        session.add(new)
        await session.flush()
        return new
    existing.source_type = source_type
    existing.config_json = config_json
    existing.enabled = enabled
    await session.flush()
    return existing


async def mark_source_polled(
    session: AsyncSession,
    source_id: int,
    error: str | None = None,
) -> None:
    """Обновить last_polled_at + опционально last_error."""
    src = await session.get(Source, source_id)
    if src is None:
        return
    src.last_polled_at = datetime.now(timezone.utc)
    src.last_error = error
    await session.flush()


async def insert_raw_event_if_new(
    session: AsyncSession,
    *,
    source_id: int,
    external_id: str,
    title: str | None,
    content: str,
    url: str | None,
    published_at: datetime,
    raw_payload: dict[str, Any] | None = None,
) -> RawEvent | None:
    """Insert с ON CONFLICT DO NOTHING по (source_id, external_id).
    Возвращает RawEvent если запись новая, иначе None.
    """
    stmt = (
        pg_insert(RawEvent)
        .values(
            source_id=source_id,
            external_id=external_id,
            title=title,
            content=content,
            url=url,
            published_at=published_at,
            raw_payload=raw_payload,
        )
        .on_conflict_do_nothing(index_elements=["source_id", "external_id"])
        .returning(RawEvent.id)
    )
    result = await session.execute(stmt)
    new_id = result.scalar_one_or_none()
    if new_id is None:
        return None  # дубликат
    return await session.get(RawEvent, new_id)


async def save_signal(
    session: AsyncSession,
    *,
    raw_event_id: int,
    message_text: str,
    telegram_chat_id: int | None,
    telegram_message_id: int | None,
) -> Signal:
    sig = Signal(
        raw_event_id=raw_event_id,
        message_text=message_text,
        telegram_chat_id=telegram_chat_id,
        telegram_message_id=telegram_message_id,
    )
    session.add(sig)
    await session.flush()
    return sig
