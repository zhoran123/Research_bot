"""Базовый интерфейс источника данных.

Все конкретные источники (Binance, Coinbase, RSS-фиды и т.д.) наследуются
от AbstractSource и реализуют `fetch()`. `RawEventDTO` — промежуточный
формат, который потом сохраняется в таблицу raw_events.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class RawEventDTO:
    """Нормализованное событие до сохранения в БД."""

    external_id: str
    title: str | None
    content: str
    url: str | None
    published_at: datetime
    raw_payload: dict[str, Any] = field(default_factory=dict)


class AbstractSource(ABC):
    """Контракт всех источников.

    Атрибут `name` должен совпадать с `sources.name` в БД, чтобы main loop
    мог связать DTO с конкретной строкой sources.
    """

    name: str
    polling_interval_seconds: int

    @abstractmethod
    async def fetch(self) -> list[RawEventDTO]:
        """Вернуть список свежих событий с момента предыдущего вызова.

        Реализация может либо хранить cursor в `bot_state`, либо просто
        отдавать всё последнее окно — дедупликация всё равно произойдёт
        по UNIQUE (source_id, external_id) при insert'е.
        """
