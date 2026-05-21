"""Утилиты работы с датами/временем."""
from __future__ import annotations

from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def from_ms(ms: int | float) -> datetime:
    """Binance отдаёт published_at в миллисекундах от epoch."""
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)


def to_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
