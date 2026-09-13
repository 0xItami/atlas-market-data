from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from atlas.domain.market_data import MarketEvent, MarketEventType


def test_trade_event_normalizes_symbol() -> None:
    event = MarketEvent(
        event_type=MarketEventType.TRADE,
        source="test",
        symbol=" aapl ",
        sequence=1,
        occurred_at=datetime.now(UTC),
        price=Decimal("201.25"),
        size=Decimal("10"),
    )

    assert event.symbol == "AAPL"


def test_trade_requires_price_and_size() -> None:
    with pytest.raises(ValidationError, match="trade events require price and size"):
        MarketEvent(
            event_type=MarketEventType.TRADE,
            source="test",
            symbol="AAPL",
            sequence=1,
            occurred_at=datetime.now(UTC),
        )


def test_quote_rejects_crossed_market() -> None:
    with pytest.raises(ValidationError, match="bid price cannot exceed ask price"):
        MarketEvent(
            event_type=MarketEventType.QUOTE,
            source="test",
            symbol="AAPL",
            sequence=1,
            occurred_at=datetime.now(UTC),
            bid_price=Decimal("101"),
            bid_size=Decimal("1"),
            ask_price=Decimal("100"),
            ask_size=Decimal("1"),
        )


def test_event_requires_timezone_aware_timestamps() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        MarketEvent(
            event_type=MarketEventType.TRADE,
            source="test",
            symbol="AAPL",
            sequence=1,
            occurred_at=datetime.now(UTC).replace(tzinfo=None),
            price=Decimal("100"),
            size=Decimal("1"),
        )
