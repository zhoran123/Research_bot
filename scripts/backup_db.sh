#!/bin/bash
# Бэкап БД cryptosignals. Запускается из cron раз в сутки.
# Хранит последние 14 дампов, остальные удаляет.

set -euo pipefail

BACKUP_DIR="/home/cryptobot/backups"
DATE="$(date -u +%Y%m%d_%H%M%S)"
OUT="$BACKUP_DIR/db_${DATE}.sql.gz"

mkdir -p "$BACKUP_DIR"

# Пароль берётся из ~/.pgpass (рекомендуется) или из переменной PGPASSWORD.
pg_dump -h localhost -U cryptobot cryptosignals | gzip > "$OUT"

# Чистим старые
find "$BACKUP_DIR" -type f -name 'db_*.sql.gz' -mtime +14 -delete

echo "Backup written: $OUT"
