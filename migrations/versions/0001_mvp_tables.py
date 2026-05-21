"""MVP tables: sources, raw_events, signals, bot_state.

На Этапе 1 нам нужны только эти четыре таблицы. classified_events,
token_metadata_cache, watchlist_overrides, signal_feedback добавим
в последующих миграциях по мере роста pipeline.

Revision ID: 0001
Revises:
Create Date: 2026-05-20
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("source_type", sa.String(50), nullable=False),
        sa.Column("config_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_polled_at", sa.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )

    op.create_table(
        "raw_events",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "source_id",
            sa.Integer(),
            sa.ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("external_id", sa.String(500), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("published_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column(
            "collected_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("raw_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.UniqueConstraint("source_id", "external_id", name="uq_raw_events_source_external"),
    )
    op.create_index(
        "idx_raw_events_published",
        "raw_events",
        [sa.text("published_at DESC")],
    )
    op.create_index("idx_raw_events_collected", "raw_events", ["collected_at"])

    op.create_table(
        "signals",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "raw_event_id",
            sa.BigInteger(),
            sa.ForeignKey("raw_events.id", ondelete="CASCADE"),
            nullable=False,
        ),
        # Поля classified_event_id, primary_token, horizons и т.д. появятся на Этапах 2-3.
        # В MVP мы ещё не классифицируем и не обогащаем — оставляем минимум.
        sa.Column("message_text", sa.Text(), nullable=False),
        sa.Column("telegram_chat_id", sa.BigInteger(), nullable=True),
        sa.Column("telegram_message_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "sent_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_signals_sent_at", "signals", [sa.text("sent_at DESC")])

    op.create_table(
        "bot_state",
        sa.Column("key", sa.String(100), primary_key=True),
        sa.Column("value", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("bot_state")
    op.drop_index("idx_signals_sent_at", table_name="signals")
    op.drop_table("signals")
    op.drop_index("idx_raw_events_collected", table_name="raw_events")
    op.drop_index("idx_raw_events_published", table_name="raw_events")
    op.drop_table("raw_events")
    op.drop_table("sources")
