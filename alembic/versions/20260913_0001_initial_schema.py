"""Create the market event table.

Revision ID: 20260913_0001
Revises:
Create Date: 2026-09-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20260913_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "market_events",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_type", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("price", sa.Numeric(20, 8), nullable=True),
        sa.Column("size", sa.Numeric(20, 8), nullable=True),
        sa.Column("bid_price", sa.Numeric(20, 8), nullable=True),
        sa.Column("bid_size", sa.Numeric(20, 8), nullable=True),
        sa.Column("ask_price", sa.Numeric(20, 8), nullable=True),
        sa.Column("ask_size", sa.Numeric(20, 8), nullable=True),
        sa.CheckConstraint("sequence >= 0", name=op.f("ck_market_events_sequence_non_negative")),
        sa.PrimaryKeyConstraint("event_id", name="pk_market_events"),
        sa.UniqueConstraint("source", "symbol", "sequence", name="uq_market_event_sequence"),
    )
    op.create_index(
        "ix_market_events_symbol_occurred_at",
        "market_events",
        ["symbol", "occurred_at"],
    )


def downgrade() -> None:
    op.drop_table("market_events")
