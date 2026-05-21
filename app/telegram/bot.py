"""Telegram bot (aiogram 3) — на MVP только отправка сообщений в канал.

Callback-обработчики (Взял сделку / Пропустил / Это шум) и команды
(/status, /watch и т.д.) появятся на Этапе 3.
"""
from __future__ import annotations

import structlog
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError

from app.config import settings

log = structlog.get_logger(__name__)


class TelegramSender:
    """Тонкая обёртка над aiogram.Bot."""

    def __init__(self, token: str | None = None) -> None:
        token = token or settings.telegram_bot_token
        if not token:
            raise RuntimeError(
                "TELEGRAM_BOT_TOKEN не задан в .env — отправка в Telegram невозможна"
            )
        self._bot = Bot(
            token=token,
            default=DefaultBotProperties(
                parse_mode=ParseMode.HTML,
                link_preview_is_disabled=False,
            ),
        )

    @property
    def bot(self) -> Bot:
        return self._bot

    async def send_to_main(self, text: str) -> int | None:
        return await self._send(settings.telegram_main_channel_id, text)

    async def send_to_debug(self, text: str) -> int | None:
        if not settings.enable_debug_channel or not settings.telegram_debug_channel_id:
            return None
        return await self._send(settings.telegram_debug_channel_id, text)

    async def _send(self, chat_id: int, text: str) -> int | None:
        if not chat_id:
            log.warning("telegram.skip_empty_chat", chat_id=chat_id)
            return None
        try:
            msg = await self._bot.send_message(chat_id=chat_id, text=text)
            log.info("telegram.sent", chat_id=chat_id, message_id=msg.message_id)
            return msg.message_id
        except TelegramAPIError as exc:
            log.error("telegram.send_failed", chat_id=chat_id, error=str(exc))
            return None

    async def close(self) -> None:
        await self._bot.session.close()
