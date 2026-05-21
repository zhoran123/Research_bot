"""Тонкая обёртка над httpx с разумными дефолтами."""
from __future__ import annotations

import httpx

from app.config import settings

DEFAULT_HEADERS = {
    "User-Agent": "CryptoSignalsBot/0.1 (+https://github.com/your/repo)",
    "Accept": "application/json, text/html, */*",
}


def make_async_client(**kwargs) -> httpx.AsyncClient:
    """Фабрика AsyncClient с timeout и UA по умолчанию.

    Использовать с `async with make_async_client() as client: ...`.
    """
    timeout = kwargs.pop("timeout", settings.http_timeout_seconds)
    headers = {**DEFAULT_HEADERS, **kwargs.pop("headers", {})}
    return httpx.AsyncClient(timeout=timeout, headers=headers, **kwargs)
