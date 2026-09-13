from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from atlas.db.base import Base

PRICE = Numeric(20, 8)
QUANTITY = Numeric(20, 8)


class MarketEventRecord(Base):
    __tablename__ = "market_events"
    __table_args__ = (
        UniqueConstraint("source", "symbol", "sequence", name="uq_market_event_sequence"),
        CheckConstraint("sequence >= 0", name="sequence_non_negative"),
        Index("ix_market_events_symbol_occurred_at", "symbol", "occurred_at"),
    )

    event_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(32))
    symbol: Mapped[str] = mapped_column(String(32))
    sequence: Mapped[int] = mapped_column(BigInteger)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    price: Mapped[Decimal | None] = mapped_column(PRICE)
    size: Mapped[Decimal | None] = mapped_column(QUANTITY)
    bid_price: Mapped[Decimal | None] = mapped_column(PRICE)
    bid_size: Mapped[Decimal | None] = mapped_column(QUANTITY)
    ask_price: Mapped[Decimal | None] = mapped_column(PRICE)
    ask_size: Mapped[Decimal | None] = mapped_column(QUANTITY)
