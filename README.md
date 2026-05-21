# Crypto Signals Bot — MVP (Этап 1)

Персональный бот, который опрашивает анонсы Binance и шлёт каждое новое сообщение
в твой Telegram-канал. Это Этап 1 из ТЗ — фундамент для последующих этапов
(добавление других источников, классификация Haiku, обогащение метаданными,
финальный анализ Sonnet).

## Что уже умеет MVP

- Опрашивает Binance announcements каждые 30 секунд
- Сохраняет события в Postgres с дедупликацией по `(source_id, external_id)`
- Шлёт каждое новое событие в Telegram (основной канал)
- Пишет старт-апы / ошибки в debug-канал
- Перезапускается через systemd при падении
- Логирует структурированным JSON через structlog

## Что ещё НЕ делает (планируется на следующих этапах)

- Не классифицирует значимость событий (нет LLM на Этапе 1)
- Не фильтрует по капе/объёму
- Нет inline-кнопок и callback'ов
- Один источник (Binance) — Coinbase/OKX/Bybit/RSS/Telegram-каналы будут добавлены на Этапе 2

---

## Шаг 1. Заказ VPS на Aeza

1. Зарегистрируйся на [aeza.net](https://aeza.net), пополни баланс на ~$15.
2. Закажи VPS:
   - **Тариф**: Premium NVMe SSD
   - **CPU/RAM/Диск**: 2 vCPU / 4 GB / 60 GB
   - **ОС**: Ubuntu 24.04 LTS
   - **Локация**: Хельсинки или Франкфурт (НЕ российские — Anthropic API не работает с RU IP)
   - **Бэкапы**: включи (+$1–2/мес)
3. Получи IP и root-пароль.

## Шаг 2. Базовая настройка сервера

```bash
ssh root@<IP>

# Обновление
apt update && apt upgrade -y

# Пользователь cryptobot
adduser cryptobot
usermod -aG sudo cryptobot

# SSH-ключи
mkdir -p /home/cryptobot/.ssh
cp ~/.ssh/authorized_keys /home/cryptobot/.ssh/    # если ключ настроен для root
chown -R cryptobot:cryptobot /home/cryptobot/.ssh
chmod 700 /home/cryptobot/.ssh
chmod 600 /home/cryptobot/.ssh/authorized_keys

# Запрети root SSH и пароль
sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication no/' /etc/ssh/sshd_config
systemctl restart ssh

# fail2ban + ufw
apt install -y fail2ban
systemctl enable --now fail2ban
ufw allow OpenSSH
ufw --force enable
```

## Шаг 3. Зависимости системы

```bash
# Под root
apt install -y python3.12 python3.12-venv python3-pip git build-essential \
                libpq-dev postgresql postgresql-contrib redis-server

systemctl enable --now postgresql redis-server

# Создание БД и пользователя Postgres
sudo -u postgres psql <<'SQL'
CREATE USER cryptobot WITH PASSWORD 'CHANGE_ME_TO_STRONG_PASSWORD';
CREATE DATABASE cryptosignals OWNER cryptobot;
SQL
```

## Шаг 4. Получение API-ключей

### 4.1 Telegram Bot

1. В Telegram найди `@BotFather`, команда `/newbot`, придумай имя и `_bot`-username
2. Сохрани токен (формат `123456:AA-…`)
3. Создай два канала: `Crypto Signals Main` и `Crypto Signals Debug`
4. Добавь бота в оба канала как **админа** с правом публикации сообщений
5. Получи `chat_id` каналов:
   - Перешли любое сообщение из канала в `@userinfobot`, он покажет ID канала вида `-100…`
   - ИЛИ опубликуй тест-сообщение в канал и сходи на:
     `https://api.telegram.org/bot<TOKEN>/getUpdates` — там в `channel_post.chat.id`

### 4.2 Anthropic (нужно на Этапе 2, но получи заранее)

1. [console.anthropic.com](https://console.anthropic.com) → Settings → API Keys → Create Key
2. Пополни баланс на $10–20
3. Сохрани ключ

### 4.3 CoinGecko / Etherscan / CoinMarketCal (Этап 3)

Эти ключи пока не нужны для MVP, но можно завести заранее:

- [coingecko.com/api/pricing](https://www.coingecko.com/api/pricing) — Demo plan (бесплатный)
- [etherscan.io/myapikey](https://etherscan.io/myapikey)
- [coinmarketcal.com/en/developer/register](https://coinmarketcal.com/en/developer/register)

## Шаг 5. Деплой кода

```bash
# Из-под пользователя cryptobot
su - cryptobot

# Клон репозитория (или скопируй файлы вручную через scp/rsync)
git clone https://github.com/<ВАШ_АККАУНТ>/crypto-signals-bot.git app
cd app

# venv
python3.12 -m venv ../venv
source ../venv/bin/activate
pip install --upgrade pip
pip install -e .

# Конфигурация
cp .env.example .env
nano .env
# Заполни как минимум:
#   DB_PASSWORD, TELEGRAM_BOT_TOKEN,
#   TELEGRAM_MAIN_CHANNEL_ID, TELEGRAM_DEBUG_CHANNEL_ID,
#   TELEGRAM_OWNER_USER_ID, ANTHROPIC_API_KEY (можно пустой пока)

# Миграции БД
alembic upgrade head

# Сидинг источников (создаст строку sources для Binance)
python -m scripts.seed_sources

# Ручной smoke-test источника (без записи в БД)
python -m scripts.manual_test_source
# Ожидаемый вывод: "Fetched N events" и несколько последних анонсов с Binance.
```

## Шаг 6. Запуск как сервис

```bash
sudo cp deploy/cryptobot.service /etc/systemd/system/cryptobot.service
sudo systemctl daemon-reload
sudo systemctl enable --now cryptobot

# Логи в реальном времени
journalctl -u cryptobot -f
```

В debug-канале должно появиться сообщение «✅ Crypto Signals Bot запущен (MVP)».
Когда на Binance выйдет новый анонс — он автоматически прилетит в основной канал.

## Шаг 7. (Опционально) Бэкапы

```bash
# Сделать скрипт исполняемым
chmod +x scripts/backup_db.sh

# Настроить ~/.pgpass для пароля БД (chmod 600)
echo 'localhost:5432:cryptosignals:cryptobot:CHANGE_ME' > ~/.pgpass
chmod 600 ~/.pgpass

# Добавить crontab из deploy/cron.example
crontab -e
# Вставить строку из deploy/cron.example
```

## Шаг 8. (Опционально) logrotate

```bash
sudo cp deploy/cryptobot.logrotate /etc/logrotate.d/cryptobot
sudo logrotate -d /etc/logrotate.d/cryptobot   # dry-run
```

---

## Структура проекта

```
crypto-signals-bot/
├── app/
│   ├── main.py                       # Точка входа, asyncio-воркеры
│   ├── config.py                     # Pydantic settings из .env
│   ├── logging_setup.py              # structlog
│   ├── db/
│   │   ├── models.py                 # SQLAlchemy 2.0 модели
│   │   ├── session.py                # AsyncSession factory
│   │   └── repositories.py           # CRUD-функции
│   ├── sources/
│   │   ├── base.py                   # AbstractSource + RawEventDTO
│   │   ├── binance_announcements.py  # Binance CMS API client
│   │   └── registry.py               # Список активных источников
│   ├── pipeline/
│   │   └── dispatcher.py             # На MVP — прямая отправка в Telegram
│   ├── telegram/
│   │   ├── bot.py                    # aiogram.Bot обёртка
│   │   └── formatters.py             # HTML-форматирование
│   └── utils/
│       ├── http.py                   # httpx wrapper
│       └── time.py                   # datetime utils
├── migrations/                       # Alembic
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 0001_mvp_tables.py
├── scripts/
│   ├── seed_sources.py
│   ├── manual_test_source.py
│   └── backup_db.sh
├── deploy/
│   ├── cryptobot.service             # systemd unit
│   ├── cryptobot.logrotate
│   └── cron.example
├── alembic.ini
├── pyproject.toml
├── .env.example
└── README.md
```

---

## Что дальше

Когда MVP отработает неделю стабильно (бот ловит ≥95% анонсов Binance):

- **Этап 2.** Подключаем Coinbase / OKX / Bybit / CoinDesk / The Block / DLNews
  + PeckShield/Cyvers через Telethon. Добавляем Haiku-классификатор и
  разделение main/debug канала по significance.
- **Этап 3.** CoinGecko / DefiLlama / GitHub для обогащения, фильтр по капе,
  Sonnet-аналитик с генерацией структурированного сигнала + inline-кнопки.
- **Этап 4.** On-chain (Etherscan) и календарь (CoinMarketCal).
- **Этап 5.** Тюнинг промптов, feedback-loop, статистика hit rate.

## Troubleshooting

**Бот не отправляет в канал.**
Проверь, что бот добавлен в канал как **админ** (только участник — недостаточно).
Проверь `TELEGRAM_MAIN_CHANNEL_ID` — должен быть с минусом и начинаться на `-100`.

**`alembic upgrade head` падает с `password authentication failed`.**
`DB_PASSWORD` в `.env` не совпадает с тем, что задали в `CREATE USER`. Поправь и повтори.

**`journalctl -u cryptobot` показывает ошибки Binance fetch (HTTP 451/403).**
Binance заблокировал IP. Перенеси VPS в другую локацию или поставь прокси.

**Хочу проверить, ловит ли бот новые анонсы.**
Зайди на [www.binance.com/en/support/announcement/c-48](https://www.binance.com/en/support/announcement/c-48),
посмотри последний анонс — он должен появиться в канале в течение минуты.
Если не появился — проверь логи `journalctl -u cryptobot -n 100`.
