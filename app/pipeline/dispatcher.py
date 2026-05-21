"""MVP dispatcher.

В Этапе 1 нет классификации/обогащения — мы просто берём свежее raw_event
и сразу шлём в основной канал. Это допустимо: на текущем шаге у нас один
источник (Binance announcements), и каждый его пост — потенциально интересен.

На Этапах 2-3 эта функция будет вызвана только для событий с
significance>=medium и из analyzer'а, который уже сформирует текст сообщения.
"""
from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RawEvent
from app.db.repositories import save_signal
from app.sources.base import RawEventDTO
from app.telegram.bot import TelegramSender
from app.telegram.formatters import format_raw_event_for_telegram

log = structlog.get_logger(__name__)


async def dispatch_raw_event(
    *,
    session: AsyncSession,
    sender: TelegramSender,
    raw_event_row: RawEvent,
    dto: RawEventDTO,
    source_name: str,
) -> None:
    """Сформировать сообщение, отправить в Telegram и сохранить запись в signals."""
    message_text = format_raw_event_for_telegram(dto, source_name=source_name)

    message_id = await sender.send_to_main(message_text)
    if message_id is None:
        # отправка не удалась — не сохраняем сигнал, событие останется в raw_events,
        # и при следующем запуске Telegram попробуем отправить заново (TODO Этап 2: retry)
        log.warning(
            "dispatcher.send_failed_no_signal_row",
            raw_event_id=raw_event_row.id,
            source=source_name,
        )
        return

    from app.config import settings as _settings  # локально, чтобы не плодить циклы импортов

    await save_signal(
        session,
        raw_event_id=raw_event_row.id,
        message_text=message_text,
        telegram_chat_id=_settings.telegram_main_channel_id or None,
        telegram_message_id=message_id,
    )
    log.info(
        "dispatcher.signal_saved",
        raw_event_id=raw_event_row.id,
        telegram_message_id=message_id,
        source=source_name,
    )
