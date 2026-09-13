from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MarketEventType(StrEnum):
    TRADE = "trade"
    QUOTE = "quote"


class MarketEvent(BaseModel):
    """Provider-neutral market event used across every Atlas boundary."""

    model_config = ConfigDict(frozen=True)

    event_id: UUID = Field(default_factory=uuid4)
    event_type: MarketEventType
    source: str = Field(min_length=1, max_length=32)
    symbol: str = Field(min_length=1, max_length=32)
    sequence: int = Field(ge=0)
    occurred_at: datetime
    received_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    price: Decimal | None = Field(default=None, gt=0)
    size: Decimal | None = Field(default=None, gt=0)
    bid_price: Decimal | None = Field(default=None, gt=0)
    bid_size: Decimal | None = Field(default=None, gt=0)
    ask_price: Decimal | None = Field(default=None, gt=0)
    ask_size: Decimal | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_payload_for_event_type(self) -> MarketEvent:
        if self.occurred_at.tzinfo is None or self.received_at.tzinfo is None:
            raise ValueError("market event timestamps must be timezone-aware")

        if self.event_type is MarketEventType.TRADE:
            if self.price is None or self.size is None:
                raise ValueError("trade events require price and size")
        elif any(
            value is None
            for value in (self.bid_price, self.bid_size, self.ask_price, self.ask_size)
        ):
            raise ValueError("quote events require bid and ask prices and sizes")
        elif (
            self.bid_price is not None
            and self.ask_price is not None
            and self.bid_price > self.ask_price
        ):
            raise ValueError("bid price cannot exceed ask price")
        return self

    @model_validator(mode="after")
    def normalize_symbol(self) -> MarketEvent:
        normalized = self.symbol.strip().upper()
        if normalized != self.symbol:
            object.__setattr__(self, "symbol", normalized)
        return self
