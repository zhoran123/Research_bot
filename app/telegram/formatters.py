"""Форматирование сообщений для Telegram.

На MVP мы НЕ применяем LLM-классификацию, поэтому шлём «сырой» анонс
с минимальной разметкой. Раздел 8 ТЗ описывает богатый формат —
он появится на Этапе 3 после Sonnet-аналитика.
"""
from __future__ import annotations

import html

from app.sources.base import RawEventDTO


def format_raw_event_for_telegram(event: RawEventDTO, source_name: str) -> str:
    """Простой HTML-формат: заголовок жирным, метка источника, ссылка, timestamp."""
    title = html.escape(event.title or "(без заголовка)")
    source_label = html.escape(source_name)
    url = event.url or ""
    ts = event.published_at.strftime("%Y-%m-%d %H:%M UTC")

    parts = [
        f"📰 <b>{title}</b>",
        "",
        f"🔗 Источник: <i>{source_label}</i>",
    ]
    if url:
        # экранируем URL для безопасности — но Telegram сам распарсит <a href>
        parts.append(f'<a href="{html.escape(url, quote=True)}">Открыть оригинал</a>')
    parts.append(f"⏱ {ts}")

    return "\n".join(parts)
