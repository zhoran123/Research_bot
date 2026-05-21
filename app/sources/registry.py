"""Реестр активных источников MVP.

На Этапе 1 у нас один источник — Binance. На последующих этапах сюда
добавятся Coinbase/OKX/Bybit/RSS-фиды/Telethon-каналы.
"""
from __future__ import annotations

from app.sources.base import AbstractSource
from app.sources.binance_announcements import BinanceAnnouncementsSource


def build_sources() -> list[AbstractSource]:
    return [
        BinanceAnnouncementsSource(),
    ]
