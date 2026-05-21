"""Прогнать один цикл fetch у Binance source и распечатать результат.

Полезно при первичной отладке (без записи в БД и без отправки в Telegram):
    python -m scripts.manual_test_source
"""
from __future__ import annotations

import asyncio
import json

from app.logging_setup import setup_logging
from app.sources.binance_announcements import BinanceAnnouncementsSource


async def main() -> None:
    setup_logging()
    src = BinanceAnnouncementsSource()
    events = await src.fetch()
    print(f"Fetched {len(events)} events\n")
    for ev in events[:5]:
        print(
            json.dumps(
                {
                    "external_id": ev.external_id,
                    "title": ev.title,
                    "url": ev.url,
                    "published_at": ev.published_at.isoformat(),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        print("---")


if __name__ == "__main__":
    asyncio.run(main())
