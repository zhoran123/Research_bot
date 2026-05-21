"""Binance announcements source.

Используем недокументированный (но публичный) Binance CMS endpoint, который
возвращает анонсы в JSON. Он чаще меняется, чем RSS, поэтому держим
конструктор пути к catalogId как параметр конфигурации.

catalogId = 48  — "New Cryptocurrency Listing" (раздел spot-листингов).
                 На практике важные листинги падают именно сюда.

Endpoint:
    https://www.binance.com/bapi/composite/v1/public/cms/article/list/query
        ?type=1&pageNo=1&pageSize=20&catalogId=48

Ответ (упрощённо):
    {
      "data": {
        "articles": [
          {
            "id": 123456,
            "code": "abc123",         # для построения публичного URL
            "title": "Binance Will List ...",
            "releaseDate": 1747752000000,   # ms epoch
            ...
          }
        ]
      }
    }
"""
from __future__ import annotations

from typing import Any

import httpx
import structlog

from app.config import settings
from app.sources.base import AbstractSource, RawEventDTO
from app.utils.http import make_async_client
from app.utils.time import from_ms

log = structlog.get_logger(__name__)

DEFAULT_LIST_ENDPOINT = (
    "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
)
DEFAULT_ARTICLE_URL_TPL = "https://www.binance.com/en/support/announcement/{code}"


class BinanceAnnouncementsSource(AbstractSource):
    """Polls Binance announcements API."""

    name = "binance_announcements"

    def __init__(
        self,
        catalog_id: int = 48,
        page_size: int = 20,
        polling_interval_seconds: int | None = None,
        list_endpoint: str = DEFAULT_LIST_ENDPOINT,
        article_url_tpl: str = DEFAULT_ARTICLE_URL_TPL,
    ) -> None:
        self.catalog_id = catalog_id
        self.page_size = page_size
        self.polling_interval_seconds = (
            polling_interval_seconds or settings.binance_poll_interval_seconds
        )
        self.list_endpoint = list_endpoint
        self.article_url_tpl = article_url_tpl

    async def fetch(self) -> list[RawEventDTO]:
        params = {
            "type": 1,
            "pageNo": 1,
            "pageSize": self.page_size,
            "catalogId": self.catalog_id,
        }
        try:
            async with make_async_client() as client:
                resp = await client.get(self.list_endpoint, params=params)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            # пробрасываем — main loop запишет в sources.last_error
            log.warning("binance.fetch_failed", error=str(exc))
            raise

        articles = self._extract_articles(data)
        events = [self._article_to_dto(a) for a in articles if a.get("id")]
        log.debug("binance.fetched", count=len(events))
        return events

    @staticmethod
    def _extract_articles(payload: dict[str, Any]) -> list[dict[str, Any]]:
        """Binance иногда меняет вложенность. Проверяем оба известных варианта."""
        data = payload.get("data") or {}
        # Вариант A: data.articles
        articles = data.get("articles")
        if isinstance(articles, list):
            return articles
        # Вариант B: data.catalogs[0].articles
        catalogs = data.get("catalogs")
        if isinstance(catalogs, list) and catalogs:
            inner = catalogs[0].get("articles")
            if isinstance(inner, list):
                return inner
        return []

    def _article_to_dto(self, article: dict[str, Any]) -> RawEventDTO:
        article_id = article.get("id")
        code = article.get("code") or ""
        title = (article.get("title") or "").strip() or None
        # releaseDate приходит в ms; на всякий случай fallback на createDate
        ts_ms = article.get("releaseDate") or article.get("createDate") or 0
        url = self.article_url_tpl.format(code=code) if code else None
        return RawEventDTO(
            external_id=str(article_id),
            title=title,
            # На MVP кладём в content повтор title — у Binance в этом списке
            # обычно есть только заголовок. Полное тело тянем уже на этапе обогащения.
            content=title or "",
            url=url,
            published_at=from_ms(ts_ms) if ts_ms else _now_utc_fallback(),
            raw_payload=article,
        )


def _now_utc_fallback():
    """Если в payload нет timestamp — используем текущее время.
    Лучше слегка ошибиться в published_at, чем потерять событие.
    """
    from app.utils.time import utcnow

    return utcnow()
