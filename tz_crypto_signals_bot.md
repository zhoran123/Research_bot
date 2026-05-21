# Техническое задание: Крипто-сигнал-бот (MVP без Twitter)

> Документ описывает архитектуру, технологии, схему данных и поэтапный план разработки персонального бота для мониторинга крипто-событий и отправки сигналов в Telegram.

---

## Оглавление

1. [Концепция и цели](#1-концепция-и-цели)
2. [Подготовка окружения с нуля](#2-подготовка-окружения-с-нуля)
3. [Обзор архитектуры](#3-обзор-архитектуры)
4. [Схема базы данных](#4-схема-базы-данных)
5. [Структура проекта](#5-структура-проекта)
6. [Спецификации модулей](#6-спецификации-модулей)
7. [Промпты для LLM](#7-промпты-для-llm)
8. [Форматы сообщений в Telegram](#8-форматы-сообщений-в-telegram)
9. [Поэтапный план реализации](#9-поэтапный-план-реализации)
10. [Эксплуатация и мониторинг](#10-эксплуатация-и-мониторинг)

---

## 1. Концепция и цели

### 1.1 Назначение
Персональный инструмент для мониторинга крипто-событий в реальном времени и получения торговых сигналов в Telegram. Цель — обнаруживать значимые события (листинги, регуляторика, хаки) раньше широкого рынка и принимать на их основе торговые решения.

### 1.2 Классы отслеживаемых событий (MVP)
1. **CEX-листинги** — анонсы листингов на Binance, Coinbase, OKX, Bybit
2. **Регуляторные новости** — действия SEC, MiCA, CFTC и других регуляторов
3. **Хаки и эксплойты** — взломы протоколов, мостов, бирж

### 1.3 Целевая аудитория сигналов
- **Сегмент капитализации**: Top #50–#500 базово, с расширением до #1000 при фильтре по объёму ≥ $5M/день
- **Горизонты сделок**: краткосрочный (часы–дни) и среднесрочный (недели)
- **Тип использования**: личный, не коммерческий

### 1.4 Ключевые требования
- Latency от появления события до сигнала в Telegram: **5–30 минут** (acceptable)
- Работа 24/7 на VPS
- Бюджет до $50/мес в стабильном режиме
- Возможность ретроспективного анализа всех принятых решений

---

## 2. Подготовка окружения с нуля

### 2.1 Регистрация и заказ VPS на Aeza

#### Шаги:
1. Зарегистрироваться на [aeza.net](https://aeza.net)
2. Пополнить баланс минимум на $15 (хватит на месяц с запасом)
3. Заказать VPS с характеристиками:
   - **Тариф**: Premium (NVMe SSD) или эквивалент
   - **CPU**: 2 vCPU
   - **RAM**: 4 GB
   - **Диск**: 60 GB NVMe
   - **ОС**: Ubuntu 24.04 LTS
   - **Локация**: Хельсинки или Франкфурт (НЕ российские локации — могут быть проблемы с Anthropic API)
   - **Бэкапы**: включить ($1–2/мес)

4. После активации получить:
   - IP-адрес сервера
   - Root-пароль (или загрузить свой SSH-ключ при заказе)

### 2.2 Первый вход и базовая настройка безопасности

```bash
# Вход на сервер
ssh root@<IP_СЕРВЕРА>

# Обновление системы
apt update && apt upgrade -y

# Создание пользователя для бота (не работаем под root)
adduser cryptobot
usermod -aG sudo cryptobot

# Настройка SSH-ключа для пользователя
mkdir -p /home/cryptobot/.ssh
cp ~/.ssh/authorized_keys /home/cryptobot/.ssh/  # если ключи уже есть для root
chown -R cryptobot:cryptobot /home/cryptobot/.ssh
chmod 700 /home/cryptobot/.ssh
chmod 600 /home/cryptobot/.ssh/authorized_keys

# Отключение входа root по SSH и парольной авторизации
nano /etc/ssh/sshd_config
# Установить:
#   PermitRootLogin no
#   PasswordAuthentication no

systemctl restart ssh

# Установка fail2ban для защиты от brute-force
apt install fail2ban -y
systemctl enable fail2ban
systemctl start fail2ban

# Настройка firewall (UFW)
ufw allow OpenSSH
ufw enable
```

### 2.3 Установка зависимостей

```bash
# Переключаемся на пользователя cryptobot
su - cryptobot

# Python 3.12 (идёт в Ubuntu 24.04 по умолчанию)
python3 --version

# Системные пакеты
sudo apt install -y python3-pip python3-venv git build-essential libpq-dev \
                    postgresql postgresql-contrib redis-server

# Запуск Postgres и Redis
sudo systemctl enable postgresql redis-server
sudo systemctl start postgresql redis-server

# Настройка пользователя БД
sudo -u postgres psql -c "CREATE USER cryptobot WITH PASSWORD 'ЗАМЕНИТЬ_НА_СЛОЖНЫЙ_ПАРОЛЬ';"
sudo -u postgres psql -c "CREATE DATABASE cryptosignals OWNER cryptobot;"
```

### 2.4 Получение API-ключей

#### Anthropic API
1. Зайти на [console.anthropic.com](https://console.anthropic.com)
2. Settings → API Keys → Create Key
3. Сохранить ключ в безопасном месте (показывается один раз)
4. Пополнить баланс на $10–20 для старта

#### Telegram Bot
1. В Telegram найти `@BotFather`
2. Команда `/newbot`, придумать имя и username бота
3. Сохранить полученный токен
4. Создать два канала: `Crypto Signals Main` и `Crypto Signals Debug`
5. Добавить бота в оба канала как админа с правом публикации
6. Получить `chat_id` каналов (через `@userinfobot` или API-запрос)

#### CoinGecko Demo
1. [coingecko.com/api/pricing](https://www.coingecko.com/api/pricing)
2. Demo plan (бесплатный): зарегистрироваться, получить API-ключ
3. Лимиты: 30 запросов/мин, 10k вызовов/мес — хватит с запасом

#### Etherscan
1. [etherscan.io/myapikey](https://etherscan.io/myapikey)
2. Бесплатный ключ: 5 req/sec, 100k запросов/день

#### CoinMarketCal
1. [coinmarketcal.com/en/developer/register](https://coinmarketcal.com/en/developer/register)
2. Базовый бесплатный тир, лимиты для нашей задачи приемлемые

### 2.5 Структура каталогов на сервере

```
/home/cryptobot/
├── app/                  # Код проекта (клонировать из Git)
├── venv/                 # Python virtual env
├── logs/                 # Лог-файлы
├── .env                  # Секреты и конфиги (НЕ в Git!)
└── backups/              # Локальные бэкапы БД
```

---

## 3. Обзор архитектуры

### 3.1 Высокоуровневая схема

```
┌─────────────────────────────────────────────────────────────────┐
│                       ИСТОЧНИКИ ДАННЫХ                          │
├─────────────────────────────────────────────────────────────────┤
│ • Binance/Coinbase/OKX/Bybit RSS announcements                  │
│ • CoinDesk, The Block, DLNews RSS                               │
│ • Security Telegram-каналы (PeckShield, Cyvers)                 │
│ • CoinMarketCal API (календарь событий)                         │
│ • Etherscan API (on-chain аномалии)                             │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
                    ┌───────────────────────┐
                    │   SOURCE COLLECTORS   │  (async workers, poll каждые 30–60 сек)
                    │   Нормализация в      │
                    │   единый формат       │
                    └───────────────────────┘
                                │
                                ▼
                    ┌───────────────────────┐
                    │    EVENT QUEUE        │  (Redis)
                    │    + DEDUP            │  (Postgres uniqueness check)
                    └───────────────────────┘
                                │
                                ▼
              ┌─────────────────────────────────────┐
              │   PRIMARY CLASSIFIER (Claude Haiku) │
              │   - Тип события                      │
              │   - Значимость (low/medium/high)    │
              │   - Затронутые токены                │
              └─────────────────────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                │ low                            │ medium/high
                ▼                                ▼
        ┌──────────────┐         ┌─────────────────────────┐
        │ DEBUG CHANNEL│         │ CONTEXT ENRICHMENT      │
        │ + ARCHIVE    │         │ - CoinGecko (cap/vol)   │
        └──────────────┘         │ - DefiLlama (TVL)       │
                                 │ - GitHub (активность)   │
                                 │ - Watchlist override    │
                                 └─────────────────────────┘
                                                │
                                                ▼
                                 ┌─────────────────────────┐
                                 │ FILTER (по капе/объёму) │
                                 └─────────────────────────┘
                                                │
                                                ▼
                                 ┌─────────────────────────┐
                                 │  SECONDARY ANALYZER     │
                                 │   (Claude Sonnet 4.6)   │
                                 │  - Scalp/Swing решение  │
                                 │  - Верификация          │
                                 │  - Генерация сообщения  │
                                 └─────────────────────────┘
                                                │
                                                ▼
                                 ┌─────────────────────────┐
                                 │   TELEGRAM DISPATCHER   │
                                 │   - Main channel        │
                                 │   - Debug channel       │
                                 │   - Inline buttons      │
                                 └─────────────────────────┘
                                                │
                                                ▼
                                 ┌─────────────────────────┐
                                 │  FEEDBACK COLLECTOR     │
                                 │  (callback от кнопок)   │
                                 └─────────────────────────┘
```

### 3.2 Принципы

- **Асинхронность.** Используем `asyncio` для I/O-операций.
- **Идемпотентность.** Каждое событие имеет уникальный ID; повторная обработка не должна создавать дубликаты.
- **Двухуровневая LLM-обработка.** Дешёвая модель отсеивает шум, дорогая обрабатывает значимое. Экономит ~80% LLM-бюджета.
- **Логирование всех решений.** Каждое событие и каждое принятое ботом решение сохраняется в БД с обоснованием.
- **Graceful degradation.** Если упал один источник — остальные продолжают работать.

---

## 4. Схема базы данных

### 4.1 Таблицы

#### `sources`
Конфигурация источников данных.
```sql
CREATE TABLE sources (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) UNIQUE NOT NULL,
    source_type     VARCHAR(50) NOT NULL,        -- 'rss', 'api', 'telegram_channel'
    config_json     JSONB NOT NULL,              -- {url, polling_interval, etc.}
    enabled         BOOLEAN DEFAULT TRUE,
    last_polled_at  TIMESTAMP,
    last_error      TEXT,
    created_at      TIMESTAMP DEFAULT NOW()
);
```

#### `raw_events`
Сырые события, пришедшие из источников (хранятся 60 дней).
```sql
CREATE TABLE raw_events (
    id              BIGSERIAL PRIMARY KEY,
    source_id       INTEGER NOT NULL REFERENCES sources(id),
    external_id     VARCHAR(500) NOT NULL,       -- ID для дедупликации (URL поста, etc.)
    title           TEXT,
    content         TEXT NOT NULL,
    url             TEXT,
    published_at    TIMESTAMP NOT NULL,
    collected_at    TIMESTAMP DEFAULT NOW(),
    raw_payload     JSONB,                       -- полный сырой ответ источника
    UNIQUE (source_id, external_id)
);

CREATE INDEX idx_raw_events_published ON raw_events(published_at DESC);
CREATE INDEX idx_raw_events_collected ON raw_events(collected_at);
```

#### `classified_events`
Результаты первичной классификации Haiku.
```sql
CREATE TABLE classified_events (
    id                   BIGSERIAL PRIMARY KEY,
    raw_event_id         BIGINT UNIQUE NOT NULL REFERENCES raw_events(id) ON DELETE CASCADE,
    event_type           VARCHAR(50),             -- 'listing', 'hack', 'regulatory', 'other', 'noise'
    significance         VARCHAR(20),             -- 'low', 'medium', 'high'
    affected_tokens      TEXT[],                  -- ['BTC', 'SOL', etc.]
    classifier_reasoning TEXT,
    classifier_confidence NUMERIC(3,2),
    haiku_input_tokens   INTEGER,
    haiku_output_tokens  INTEGER,
    classified_at        TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_classified_significance ON classified_events(significance, event_type);
```

#### `signals`
Финальные сигналы, отправленные в Telegram.
```sql
CREATE TABLE signals (
    id                  BIGSERIAL PRIMARY KEY,
    classified_event_id BIGINT NOT NULL REFERENCES classified_events(id),
    primary_token       VARCHAR(20),
    horizons            VARCHAR(20)[],           -- ['scalp', 'swing']
    direction           VARCHAR(10),             -- 'long', 'short', 'neutral'
    fundamentals_score  NUMERIC(3,2),
    confidence          VARCHAR(20),             -- 'low', 'medium', 'high'
    tags                TEXT[],                  -- ['#listing', '#scalp', '#high_confidence']
    message_text        TEXT NOT NULL,
    sent_at             TIMESTAMP DEFAULT NOW(),
    telegram_message_id BIGINT,                  -- ID сообщения в Telegram канале
    sonnet_input_tokens INTEGER,
    sonnet_output_tokens INTEGER
);

CREATE INDEX idx_signals_token_time ON signals(primary_token, sent_at DESC);
```

#### `signal_feedback`
Реакция пользователя на сигналы (кнопки в Telegram).
```sql
CREATE TABLE signal_feedback (
    id           BIGSERIAL PRIMARY KEY,
    signal_id    BIGINT NOT NULL REFERENCES signals(id),
    action       VARCHAR(20) NOT NULL,           -- 'took_trade', 'skipped', 'marked_noise'
    user_note    TEXT,
    created_at   TIMESTAMP DEFAULT NOW()
);
```

#### `token_metadata_cache`
Кэш данных о токенах (CoinGecko, DefiLlama).
```sql
CREATE TABLE token_metadata_cache (
    symbol            VARCHAR(20) PRIMARY KEY,
    coingecko_id      VARCHAR(100),
    market_cap_usd    NUMERIC(20,2),
    market_cap_rank   INTEGER,
    volume_24h_usd    NUMERIC(20,2),
    tvl_usd           NUMERIC(20,2),
    github_repo       VARCHAR(200),
    fundamentals_data JSONB,                     -- остальные данные кучей
    last_updated_at   TIMESTAMP DEFAULT NOW()
);
```

#### `watchlist_overrides`
Ручные override для watchlist.
```sql
CREATE TABLE watchlist_overrides (
    id          SERIAL PRIMARY KEY,
    symbol      VARCHAR(20) NOT NULL,
    action      VARCHAR(20) NOT NULL,           -- 'force_include', 'force_exclude'
    reason      TEXT,
    added_at    TIMESTAMP DEFAULT NOW(),
    UNIQUE (symbol, action)
);
```

#### `bot_state`
Различная служебная информация (last-seen IDs, флаги).
```sql
CREATE TABLE bot_state (
    key         VARCHAR(100) PRIMARY KEY,
    value       JSONB NOT NULL,
    updated_at  TIMESTAMP DEFAULT NOW()
);
```

### 4.2 Политика хранения

```sql
-- CRON-задача раз в неделю удаляет старые raw_events
DELETE FROM raw_events WHERE collected_at < NOW() - INTERVAL '60 days';

-- classified_events автоматически удалятся через CASCADE
-- signals и signal_feedback хранятся вечно
```

---

## 5. Структура проекта

```
crypto_signals_bot/
├── .env.example                    # Шаблон переменных окружения
├── .gitignore
├── README.md
├── pyproject.toml                  # Зависимости (или requirements.txt)
├── alembic.ini                     # Миграции БД
├── migrations/                     # SQL-миграции Alembic
│
├── app/
│   ├── __init__.py
│   ├── main.py                     # Точка входа, запуск всех воркеров
│   ├── config.py                   # Загрузка .env, конфигурация
│   ├── logging_setup.py            # Настройка логгеров
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py               # SQLAlchemy модели (по таблицам выше)
│   │   ├── session.py              # AsyncSession factory
│   │   └── repositories.py         # CRUD-функции для каждой таблицы
│   │
│   ├── sources/                    # Сборщики данных
│   │   ├── __init__.py
│   │   ├── base.py                 # AbstractSource (интерфейс)
│   │   ├── rss_source.py           # Универсальный RSS-парсер
│   │   ├── binance_announcements.py
│   │   ├── coinbase_announcements.py
│   │   ├── okx_announcements.py
│   │   ├── bybit_announcements.py
│   │   ├── coindesk_rss.py
│   │   ├── theblock_rss.py
│   │   ├── dlnews_rss.py
│   │   ├── peckshield_telegram.py  # Чтение публичного TG-канала
│   │   ├── coinmarketcal_api.py
│   │   └── onchain_etherscan.py
│   │
│   ├── pipeline/                   # Основной pipeline обработки
│   │   ├── __init__.py
│   │   ├── queue.py                # Redis-обёртка
│   │   ├── dedup.py                # Логика дедупликации
│   │   ├── classifier.py           # Haiku-классификатор
│   │   ├── enricher.py             # Обогащение метаданными
│   │   ├── filter.py                # Фильтрация по watchlist/капе
│   │   ├── analyzer.py             # Sonnet-аналитик
│   │   └── dispatcher.py           # Отправка в Telegram
│   │
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── anthropic_client.py     # Обёртка Anthropic SDK
│   │   ├── prompts.py              # Все промпты в одном месте
│   │   └── schemas.py              # Pydantic-схемы ответов LLM
│   │
│   ├── external/                   # Клиенты внешних API
│   │   ├── __init__.py
│   │   ├── coingecko.py
│   │   ├── defillama.py
│   │   ├── etherscan.py
│   │   └── github.py
│   │
│   ├── telegram/
│   │   ├── __init__.py
│   │   ├── bot.py                  # aiogram бот, callback-handlers
│   │   ├── formatters.py           # Форматирование сообщений
│   │   └── keyboards.py            # Inline-клавиатуры
│   │
│   ├── watchlist/
│   │   ├── __init__.py
│   │   ├── manager.py              # Загрузка динамического watchlist
│   │   └── filters.py              # Применение фильтров
│   │
│   ├── tasks/                      # Периодические задачи (APScheduler)
│   │   ├── __init__.py
│   │   ├── scheduler.py
│   │   ├── refresh_watchlist.py    # Раз в день обновляет CoinGecko топ
│   │   ├── refresh_metadata.py     # Раз в час обновляет данные топ-токенов
│   │   ├── cleanup_raw_events.py   # Раз в неделю чистит старые raw_events
│   │   └── healthcheck.py          # Каждые 15 мин проверяет состояние
│   │
│   └── utils/
│       ├── __init__.py
│       ├── http.py                 # async HTTP-клиент (httpx wrapper)
│       └── time.py                 # Утилиты для дат
│
├── scripts/                        # Утилитарные скрипты
│   ├── seed_sources.py             # Заполнить таблицу sources начальными данными
│   ├── backup_db.sh                # Бэкап Postgres
│   └── manual_test_source.py       # Запустить один источник вручную
│
└── tests/                          # Тесты (опционально, рекомендуется)
    ├── conftest.py
    ├── test_sources/
    ├── test_pipeline/
    └── test_llm/
```

---

## 6. Спецификации модулей

### 6.1 `app/sources/base.py` — Базовый интерфейс источника

```python
class AbstractSource:
    name: str
    polling_interval_seconds: int

    async def fetch(self) -> list[RawEvent]:
        """Возвращает список новых событий с момента последнего вызова."""
        raise NotImplementedError

    def deduplicate_id(self, event_data: dict) -> str:
        """Стабильный ID события для дедупликации (URL, hash контента и т.д.)."""
        raise NotImplementedError
```

Все источники наследуются от `AbstractSource`.

### 6.2 Источники данных

#### Binance Announcements
- **URL**: `https://www.binance.com/en/support/announcement/c-48?navId=48` (HTML-страница)
- **Альтернатива**: RSS `https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&pageNo=1&pageSize=20&catalogId=48`
- **Интервал опроса**: 30 секунд
- **Особенность**: Binance меняет endpoint раз в полгода, нужен fallback на парсинг HTML.

#### Coinbase Listings
- **URL**: `https://www.coinbase.com/blog/category/product-updates/rss.xml`
- **Дополнительно**: мониторим Twitter Coinbase Assets через RSS-мост (если получится в будущем)
- **Интервал**: 60 секунд

#### OKX, Bybit
- Аналогично — каждая биржа имеет RSS announcements или API.
- **OKX**: `https://www.okx.com/help/announcements-rss`
- **Bybit**: `https://announcements.bybit.com/?category=&page=1` (HTML парсинг)

#### CoinDesk, The Block, DLNews
- Все имеют RSS-фиды.
- **CoinDesk**: `https://feeds.feedburner.com/CoinDesk` (или прямой `/arc/outboundfeeds/rss`)
- **The Block**: `https://www.theblock.co/rss.xml`
- **DLNews**: `https://www.dlnews.com/arc/outboundfeeds/rss/?outputType=xml`
- **Интервал**: 60–120 секунд

#### PeckShield, Cyvers (Telegram-каналы)
- Используем библиотеку `telethon` для чтения публичных каналов
- Каналы: `@peckshieldalert`, `@cyvers_official`, `@certik_alert`
- **Интервал**: real-time (push при новом сообщении)
- Требует регистрации Telegram API (api_id, api_hash) на [my.telegram.org](https://my.telegram.org) — это бесплатно

#### CoinMarketCal
- API endpoint: `https://developers.coinmarketcal.com/v1/events`
- Получаем события на ближайшие 7 дней, раз в час
- Алерты за 24 часа до значимых событий

#### Etherscan (on-chain)
- Мониторим события на whitelist-контрактах (Aave, Compound, etc.)
- Детектим аномальные транзакции (>10% TVL за блок)
- **Интервал**: 30 секунд

### 6.3 `app/pipeline/classifier.py` — Первичный классификатор

**Логика**:
1. Берёт событие из очереди.
2. Делает запрос к Haiku 4.5 с промптом классификации.
3. Получает структурированный JSON-ответ:
   ```json
   {
     "event_type": "listing|hack|regulatory|other|noise",
     "significance": "low|medium|high",
     "affected_tokens": ["XYZ", "ABC"],
     "reasoning": "...",
     "confidence": 0.85
   }
   ```
4. Сохраняет в `classified_events`.
5. Если `significance == "noise"` — отбрасывает.
6. Если `significance == "low"` — пишет в debug-канал.
7. Если `significance >= "medium"` — отправляет в следующий этап (enricher).

### 6.4 `app/pipeline/enricher.py` — Обогащение метаданными

**Логика**:
1. Для каждого `affected_token` тянет данные из:
   - `token_metadata_cache` (если свежий — последние 60 минут)
   - Иначе CoinGecko (капа, объём, ранг)
   - DefiLlama (TVL, если DeFi-проект)
   - GitHub (последний коммит, активность за 30 дней)
2. Кладёт обновлённые данные в `token_metadata_cache`.
3. Передаёт обогащённое событие в filter.

### 6.5 `app/pipeline/filter.py` — Фильтр по watchlist

**Логика**:
1. Проверяет `watchlist_overrides`:
   - Если `force_exclude` — пропускает событие.
   - Если `force_include` — пропускает дальше без фильтра по капе.
2. Иначе применяет фильтр:
   - Капа в #50–#500 → пропускает всегда
   - Капа в #500–#1000 → пропускает если объём ≥ $5M/день
   - Капа > #1000 → отсеивает (если только не `force_include`)
3. Особый случай: для `event_type == "hack"` или `"regulatory"` (макро) — пропускает независимо от капы (это влияет на весь рынок или конкретный токен критически).

### 6.6 `app/pipeline/analyzer.py` — Финальный анализатор

**Логика**:
1. Берёт обогащённое событие.
2. Делает запрос к Sonnet 4.6 с детальным промптом.
3. Sonnet возвращает:
   ```json
   {
     "should_signal": true,
     "horizons": ["scalp", "swing"],
     "direction": "long",
     "confidence": "high",
     "fundamentals_score": 0.75,
     "tags": ["#listing", "#scalp", "#swing", "#high_confidence"],
     "message": "..."
   }
   ```
4. Если `should_signal == false` — событие пишется только в debug.
5. Если `true` — формирует сигнал и передаёт в dispatcher.

### 6.7 `app/pipeline/dispatcher.py` — Отправка в Telegram

**Логика**:
1. Форматирует сообщение (см. раздел 8).
2. Отправляет в основной канал с inline-кнопками.
3. Дублирует в debug-канал (без кнопок, с дополнительной диагностикой).
4. Сохраняет `telegram_message_id` для последующего связывания с feedback.

### 6.8 `app/telegram/bot.py` — Telegram-бот

**Функционал**:
- Обработка callback от inline-кнопок (took_trade / skipped / marked_noise)
- Команды:
  - `/status` — статус бота, последние ошибки, статистика за день
  - `/watch SYMBOL` — добавить токен в force_include
  - `/unwatch SYMBOL` — убрать override
  - `/exclude SYMBOL` — добавить в force_exclude
  - `/stats` — статистика сигналов за неделю/месяц
  - `/help` — список команд

### 6.9 `app/tasks/` — Периодические задачи

| Задача | Частота | Что делает |
|---|---|---|
| `refresh_watchlist` | 1 раз в день | Тянет топ-1000 с CoinGecko, обновляет `token_metadata_cache` |
| `refresh_metadata` | каждый час | Обновляет данные о токенах из watchlist |
| `cleanup_raw_events` | 1 раз в неделю | Удаляет `raw_events` старше 60 дней |
| `healthcheck` | каждые 15 мин | Проверяет, что все источники активны; алерт в debug при ошибке |
| `daily_digest` | 1 раз в день в 09:00 UTC | Дайджест событий за сутки + статистика |

---

## 7. Промпты для LLM

### 7.1 Промпт первичной классификации (Haiku)

```
Ты — классификатор крипто-новостей. Получаешь сырое событие и определяешь:

1. Тип события:
   - listing: листинг токена на CEX (Binance, Coinbase, OKX, Bybit, и т.д.)
   - hack: хак, эксплойт, взлом, drain, exploit
   - regulatory: действия регуляторов (SEC, CFTC, EU MiCA, лицензии, баны, штрафы)
   - other: значимое крипто-событие иного типа
   - noise: реклама, шиллинг, не-крипто-новость, повтор уже известного

2. Значимость:
   - high: топовое событие, влияет на крупные токены или весь рынок
   - medium: интересное событие, влияет на средние альты
   - low: мелкое событие, нишевое
   - (для noise значимость не нужна)

3. Затронутые токены (тикеры, без знака $): только те, что прямо названы или явно подразумеваются

4. Уверенность 0.0–1.0

ВАЖНО:
- Если событие НЕ относится к крипте — это noise
- Если это шиллинг конкретного проекта без новостной составляющей — noise
- Если событие про BTC/ETH сам по себе (без новости) — low или noise
- Один и тот же листинг, описанный двумя источниками — это не дубликат на твоём уровне, оба классифицируешь нормально

Ответ только в формате JSON, без markdown-обёрток:
{
  "event_type": "...",
  "significance": "...",
  "affected_tokens": ["..."],
  "reasoning": "краткое обоснование 1-2 предложения",
  "confidence": 0.0
}

СОБЫТИЕ:
Источник: {source_name}
Заголовок: {title}
Текст: {content}
Опубликовано: {published_at}
```

### 7.2 Промпт финального анализа (Sonnet 4.6)

```
Ты — крипто-аналитик. Получаешь классифицированное событие и метаданные затронутого токена.
Твоя задача — решить, является ли это торговым сигналом, и если да — для какого горизонта.

КОНТЕКСТ СОБЫТИЯ:
- Тип: {event_type}
- Значимость: {significance}
- Затронутые токены: {affected_tokens}
- Сырой текст: {content}
- Источник: {source_name}

МЕТАДАННЫЕ ТОКЕНА {primary_token}:
- Market Cap: ${market_cap} (ранг #{rank})
- Объём 24ч: ${volume_24h}
- TVL: ${tvl} (если DeFi)
- Возраст проекта: {age_months} месяцев
- GitHub: последний коммит {last_commit_date}, {commits_last_30d} коммитов за 30 дней
- Бэкеры: {investors}
- Категория: {category}

ЛОГИКА РЕШЕНИЯ:

1. Должен ли это быть сигнал?
   - listing: всегда сигнал (для подходящих по капе)
   - hack: всегда сигнал (предупреждение!)
   - regulatory: сигнал если влияет на конкретный токен или сектор
   - other: сигнал только если можно явно идентифицировать движение цены

2. Горизонт:
   - scalp (часы-дни): подходит для resko-движений (листинг pump, panic-sell на хаке)
   - swing (недели): подходит когда фундаментал меняется (мейннет-лонч, крупное партнёрство, регуляторика)
   - Может быть оба

3. Направление:
   - long: ожидается рост
   - short: ожидается падение (хак, регуляторный негатив)
   - neutral: волатильность ожидается, но направление неясно

4. Fundamentals score (0.0-1.0):
   - 0.0-0.3: скам/мем без основы
   - 0.4-0.6: рабочий проект средней силы
   - 0.7-1.0: сильный фундаментал (tier-1 бэкеры, активная разработка, реальное использование)

5. Confidence:
   - high: подтверждено надёжным источником, фундаментал ясен
   - medium: вероятный сигнал, но есть неопределённость
   - low: спекулятивный сигнал

6. Сообщение (на русском, в формате из примеров ниже).

Ответ только JSON:
{
  "should_signal": true/false,
  "reasoning": "обоснование решения",
  "horizons": ["scalp", "swing"],
  "direction": "long/short/neutral",
  "confidence": "high/medium/low",
  "fundamentals_score": 0.0,
  "tags": ["#listing", "#scalp", ...],
  "message": "финальный текст для Telegram"
}

ПРИМЕР сообщения (для листинга с фундаменталом):
"🟢 ЛИСТИНГ BINANCE: $XYZ
Тип: spot
Горизонт: #scalp #swing
Фундаментал: 0.78 (сильный)
- Капа: $120M (#187)
- Объём 24ч: $8.5M
- Бэкеры: Paradigm, a16z
- Активный GitHub (45 коммитов за 30 дней)
Краткосрок: ожидаем impulse-move +30-80% в первые часы.
Среднесрок: добавить в watchlist для входа после консолидации.
Источник: Binance Announcements"
```

### 7.3 Замечания по промптам

- Промпты будут эволюционировать. Версионируем их в коде (`PROMPT_VERSION = "v1.2"`), сохраняем версию в `classified_events.classifier_version`.
- Для тюнинга — собираем few-shot примеры (особенно негативные — "вот это шум, не сигналь").

---

## 8. Форматы сообщений в Telegram

### 8.1 Основной канал

```
🟢 ЛИСТИНГ BINANCE: $XYZ
Тип: spot
Горизонт: #scalp #swing
Фундаментал: 0.78 (сильный)

📊 Капа: $120M (#187)
📈 Объём 24ч: $8.5M
💼 Бэкеры: Paradigm, a16z
⚡ Активный GitHub (45 коммитов за 30 дней)

📌 Краткосрок: ожидаем impulse-move +30-80% в первые часы.
📌 Среднесрок: добавить в watchlist для входа после консолидации.

🔗 Источник: https://www.binance.com/...
⏱ {timestamp}

[Взял сделку] [Пропустил] [Это шум]
```

### 8.2 Хак (предупреждение)

```
🔴 ХАК: Cetus Protocol
Затронутые токены: $CETUS, экосистема Sui

⚠️ Эксплойт смарт-контракта, оценочные потери $200M+
Источник: PeckShield

📌 Краткосрок: SHORT / выход из позиции
📌 Эффект на сектор: давление на DeFi-токены Sui
📌 Возможный отскок конкурентов (Aftermath, Navi)

🔗 https://twitter.com/peckshieldalert/...
⏱ {timestamp}

[Взял сделку] [Пропустил] [Это шум]
```

### 8.3 Debug-канал

```
[DEBUG] event_id=12534
Источник: CoinDesk RSS
Заголовок: "Some article"

Classifier: medium / regulatory / [SOL, USDT]
Confidence: 0.72
Reasoning: "Статья упоминает решение SEC..."

Enricher:
- SOL: cap $58B (#5), vol $1.2B
- Filter: passed (#5 в диапазоне)

Analyzer:
- Decision: NOT a signal
- Reasoning: "Решение SEC касается старого дела, уже отыграно рынком"

⏱ {timestamp}
```

---

## 9. Поэтапный план реализации

> Принцип: каждый этап даёт работающую систему, которая что-то полезное делает. Не строим всё сразу.

### Этап 1: MVP — один источник, базовый pipeline (1–2 недели)

**Цель**: получить рабочий бот, который ловит листинги Binance и шлёт в Telegram. Без LLM, без фильтров, без верификации.

**Объём работ**:
1. Подготовка окружения (раздел 2)
2. Создание Git-репозитория, базовая структура проекта
3. Установка Postgres, Redis, миграции (только таблицы `sources`, `raw_events`, `signals`, `bot_state`)
4. Реализация `app/sources/binance_announcements.py` + универсальный `rss_source.py`
5. Минимальный `dispatcher.py`: при появлении нового события — сразу слать в Telegram (без классификации)
6. `app/telegram/bot.py` без callback-обработки, только отправка
7. `app/main.py` запускает воркер, который раз в 30 секунд опрашивает Binance
8. `systemd`-сервис для автозапуска

**Acceptance**:
- Бот работает 24/7 на сервере
- При появлении нового анонса на Binance — приходит сообщение в Telegram в течение 30–60 секунд
- При перезагрузке сервера бот сам поднимается
- В БД корректно сохраняются raw_events без дублей

**Проверочный кейс**: следим неделю. Считаем, сколько Binance-анонсов появилось, сколько словил бот. Должно быть 100%.

---

### Этап 2: Расширение источников + классификация Haiku (2–3 недели)

**Цель**: подключить остальные источники, добавить LLM-классификацию, разделить main/debug каналы.

**Объём работ**:
1. Добавить таблицу `classified_events` (миграция)
2. Реализовать `app/llm/anthropic_client.py` + `prompts.py`
3. Реализовать `app/pipeline/classifier.py`
4. Подключить источники: Coinbase, OKX, Bybit, CoinDesk, The Block, DLNews
5. Подключить PeckShield/Cyvers через Telethon
6. Разделить отправку на main/debug каналы по `significance`
7. Логирование расходов LLM в БД (для контроля бюджета)

**Acceptance**:
- В сутки приходит 5–15 сообщений в main, 30–100 в debug
- Haiku корректно классифицирует ≥85% событий (проверяется ручным просмотром debug за неделю)
- Расход на LLM не превышает $1.5/день

**Проверочный кейс**: 7 дней работы → ручной аудит 100 случайных событий из debug. Считаем долю false negative (важное в debug) и false positive (шум в main).

---

### Этап 3: Обогащение, фильтр и финальный анализ Sonnet (2–3 недели)

**Цель**: добавить контекст о токенах, фильтр по капе/объёму, финальный анализ с генерацией структурированного сигнала.

**Объём работ**:
1. Таблицы `signals`, `token_metadata_cache`, `watchlist_overrides`
2. Клиенты CoinGecko, DefiLlama, GitHub
3. `pipeline/enricher.py` + `pipeline/filter.py`
4. `pipeline/analyzer.py` с Sonnet 4.6
5. Обновлённый dispatcher с inline-кнопками
6. Команды бота: `/watch`, `/unwatch`, `/exclude`, `/status`
7. Таблица `signal_feedback` + callback-handler
8. `tasks/refresh_watchlist.py`

**Acceptance**:
- Сигналы в Telegram имеют структуру с метаданными
- Кнопки работают, реакция сохраняется в БД
- В сутки приходит 2–8 сигналов в main (после второго фильтра)
- Расход LLM не превышает $2/день

---

### Этап 4: On-chain триггеры и календарь (1–2 недели)

**Цель**: добавить недостающие источники сигналов и упреждающие алерты.

**Объём работ**:
1. `sources/onchain_etherscan.py` — мониторинг whitelist-контрактов
2. `sources/coinmarketcal_api.py` — календарь + алерты за 24ч до события
3. Логика приоритетных событий (`#high_confidence` при подтверждении из 2+ источников)
4. `tasks/daily_digest.py`

**Acceptance**:
- Хак Cetus / любой известный был бы пойман не позже, чем за 5 минут после публикации PeckShield
- Календарные алерты за 24ч до значимых событий

---

### Этап 5: Тюнинг и feedback-loop (постоянно)

**Цель**: довести до полезного для торговли инструмента.

**Что делать постоянно**:
1. Просмотр debug-канала, тюнинг промптов под пропуски и ложные срабатывания
2. Расширение/сужение whitelist источников
3. Анализ статистики кнопок: какие типы сигналов реально торгуются, какие игнорируются
4. Расчёт hit rate (через 1 час / 1 день после сигнала проверять цену токена)
5. Возможное добавление Twitter через third-party провайдера, если без него теряем существенную часть alpha

---

## 10. Эксплуатация и мониторинг

### 10.1 systemd-юниты

Создать `/etc/systemd/system/cryptobot.service`:
```ini
[Unit]
Description=Crypto Signals Bot
After=network.target postgresql.service redis-server.service

[Service]
Type=simple
User=cryptobot
WorkingDirectory=/home/cryptobot/app
Environment="PATH=/home/cryptobot/venv/bin"
ExecStart=/home/cryptobot/venv/bin/python -m app.main
Restart=always
RestartSec=10
StandardOutput=append:/home/cryptobot/logs/bot.log
StandardError=append:/home/cryptobot/logs/bot-error.log

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable cryptobot
sudo systemctl start cryptobot
```

### 10.2 Логи и ротация

Использовать `logrotate` для `/home/cryptobot/logs/*.log`:
```
/home/cryptobot/logs/*.log {
    daily
    rotate 14
    compress
    delaycompress
    missingok
    notifempty
    create 0640 cryptobot cryptobot
}
```

### 10.3 Бэкапы

Скрипт `scripts/backup_db.sh`:
```bash
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump -U cryptobot cryptosignals | gzip > /home/cryptobot/backups/db_$DATE.sql.gz
find /home/cryptobot/backups -name "db_*.sql.gz" -mtime +14 -delete
```

CRON: `0 3 * * * /home/cryptobot/app/scripts/backup_db.sh`

### 10.4 Мониторинг

- Healthcheck-задача каждые 15 минут шлёт ping на `healthchecks.io` (бесплатный план)
- При непрохождении в течение часа — email-алерт от healthchecks.io
- Алерт в debug-канал при ошибке источника (но не чаще раза в час, чтобы не спамить)

### 10.5 Контроль бюджета LLM

- В таблице `classified_events` и `signals` хранятся `input_tokens` и `output_tokens`
- Ежедневная задача суммирует расход и пишет в debug-канал отчёт
- При превышении $2/день шлёт предупреждение

---

## Приложение A: Список переменных окружения (`.env`)

```env
# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=cryptosignals
DB_USER=cryptobot
DB_PASSWORD=<сложный_пароль>

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...
HAIKU_MODEL=claude-haiku-4-5-20251001
SONNET_MODEL=claude-sonnet-4-6

# Telegram
TELEGRAM_BOT_TOKEN=<токен_от_BotFather>
TELEGRAM_MAIN_CHANNEL_ID=-100<id>
TELEGRAM_DEBUG_CHANNEL_ID=-100<id>
TELEGRAM_OWNER_USER_ID=<ваш_user_id>

# Telethon (для чтения PeckShield)
TELETHON_API_ID=<api_id>
TELETHON_API_HASH=<api_hash>
TELETHON_SESSION_NAME=cryptobot

# External APIs
COINGECKO_API_KEY=<key>
ETHERSCAN_API_KEY=<key>
COINMARKETCAL_API_KEY=<key>

# Limits
DAILY_LLM_BUDGET_USD=2.0
ENABLE_DEBUG_CHANNEL=true
```

---

## Приложение B: Минимальный набор зависимостей (`pyproject.toml`)

```toml
[project]
name = "crypto-signals-bot"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "aiogram>=3.4.0",            # Telegram-бот
    "anthropic>=0.40.0",          # LLM SDK
    "apscheduler>=3.10.0",        # Периодические задачи
    "asyncpg>=0.29.0",            # Async Postgres
    "feedparser>=6.0.10",         # RSS-парсинг
    "httpx>=0.27.0",              # Async HTTP
    "pydantic>=2.7.0",            # Валидация и схемы
    "pydantic-settings>=2.2.0",   # Загрузка .env
    "redis>=5.0.0",               # Очереди
    "sqlalchemy>=2.0.30",         # ORM
    "alembic>=1.13.0",            # Миграции
    "telethon>=1.36.0",           # Чтение TG-каналов
    "structlog>=24.1.0",          # Логирование
]
```

---

## Следующие шаги

Когда ТЗ согласовано — переходим к **Этапу 1 (MVP)**. Я подготовлю:
1. Подробные пошаговые инструкции для каждой команды настройки сервера
2. Готовый код для всех модулей Этапа 1 (Binance source, dispatcher, telegram bot, main loop)
3. Миграции БД
4. systemd-юнит, README с инструкциями запуска

Любые правки к ТЗ можно вносить итеративно. Если какой-то раздел нужно детализировать дополнительно или, наоборот, упростить — скажите.
