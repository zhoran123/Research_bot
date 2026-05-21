"""Точка входа MVP.

Запускает один async-таск на каждый источник из registry.build_sources().
Каждый таск:
    1. Опрашивает источник (fetch)
    2. Сохраняет новые события в raw_events (UNIQUE отсекает дубли)
    3. Для каждого нового события вызывает dispatcher → Telegram + signals
    4. Спит polling_interval_seconds и повторяет

Graceful shutdown по SIGINT/SIGTERM (systemd шлёт SIGTERM при `stop`).
"""
from __future__ import annotations

import asyncio
import signal
from contextlib import suppress

import structlog

from app.config import settings
from app.db.repositories import (
    insert_raw_event_if_new,
    mark_source_polled,
    upsert_source,
)
from app.db.session import engine, get_session
from app.logging_setup import get_logger, setup_logging
from app.pipeline.dispatcher import dispatch_raw_event
from app.sources.base import AbstractSource
from app.sources.registry import build_sources
from app.telegram.bot import TelegramSender


async def _ensure_source_row(source: AbstractSource) -> int:
    """Гарантирует наличие строки sources для данного источника. Возвращает id."""
    async with get_session() as session:
        row = await upsert_source(
            session,
            name=source.name,
            source_type="api",  # MVP: всё через HTTP-API/RSS
            config_json={
                "polling_interval_seconds": source.polling_interval_seconds,
            },
            enabled=True,
        )
        return row.id


async def source_worker(source: AbstractSource, sender: TelegramSender) -> None:
    log = get_logger("source_worker").bind(source=source.name)
    source_id = await _ensure_source_row(source)
    log.info("worker.started", source_id=source_id, interval=source.polling_interval_seconds)

    while True:
        try:
            events = await source.fetch()
        except Exception as exc:
            # Любая ошибка fetch — логируем, пишем last_error и продолжаем.
            log.error("worker.fetch_error", error=str(exc))
            async with get_session() as session:
                await mark_source_polled(session, source_id, error=str(exc)[:500])
            await asyncio.sleep(source.polling_interval_seconds)
            continue

        new_count = 0
        for dto in events:
            async with get_session() as session:
                new_row = await insert_raw_event_if_new(
                    session,
                    source_id=source_id,
                    external_id=dto.external_id,
                    title=dto.title,
                    content=dto.content,
                    url=dto.url,
                    published_at=dto.published_at,
                    raw_payload=dto.raw_payload,
                )
                if new_row is None:
                    continue  # дубликат, не шлём
                new_count += 1
                # Сразу отправляем в Telegram в той же транзакции.
                # Если отправка упадёт — signal не сохранится, но raw_event останется
                # (мы уже за пределами upsert). Дубль raw_event повторно не отправится.
                await dispatch_raw_event(
                    session=session,
                    sender=sender,
                    raw_event_row=new_row,
                    dto=dto,
                    source_name=source.name,
                )

        async with get_session() as session:
            await mark_source_polled(session, source_id, error=None)
        if new_count:
            log.info("worker.cycle_done", new_events=new_count)
        else:
            log.debug("worker.cycle_done", new_events=0)

        await asyncio.sleep(source.polling_interval_seconds)


async def amain() -> None:
    setup_logging()
    log = get_logger("main")
    log.info("startup", env=settings.env)

    sender = TelegramSender()

    # Стартовое сообщение в debug-канал — чтобы видеть рестарты бота.
    await sender.send_to_debug("✅ <b>Crypto Signals Bot</b> запущен (MVP).")

    sources = build_sources()
    log.info("startup.sources", count=len(sources), names=[s.name for s in sources])

    tasks = [asyncio.create_task(source_worker(s, sender)) for s in sources]

    # Graceful shutdown
    stop_event = asyncio.Event()

    def _request_stop() -> None:
        log.info("shutdown.signal_received")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            # NotImplementedError — на Windows, там сигналов нет
            loop.add_signal_handler(sig, _request_stop)

    await stop_event.wait()
    log.info("shutdown.cancelling_tasks", n=len(tasks))
    for t in tasks:
        t.cancel()
    for t in tasks:
        with suppress(asyncio.CancelledError):
            await t

    await sender.close()
    await engine.dispose()
    log.info("shutdown.complete")


def main() -> None:
    try:
        asyncio.run(amain())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
