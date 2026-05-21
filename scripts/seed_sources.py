"""Утилитарный скрипт: заполнить таблицу sources начальной строкой для Binance.

Запуск (с активированным venv в корне проекта):
    python -m scripts.seed_sources

Идемпотентен — повторный запуск только обновит config_json.
"""
from __future__ import annotations

import asyncio

from app.db.repositories import upsert_source
from app.db.session import engine, get_session
from app.logging_setup import get_logger, setup_logging
from app.sources.registry import build_sources


async def main() -> None:
    setup_logging()
    log = get_logger("seed_sources")

    sources = build_sources()
    async with get_session() as session:
        for src in sources:
            row = await upsert_source(
                session,
                name=src.name,
                source_type="api",
                config_json={"polling_interval_seconds": src.polling_interval_seconds},
                enabled=True,
            )
            log.info("source.upserted", id=row.id, name=row.name)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
