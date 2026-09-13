from __future__ import annotations

import asyncio
import random
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal

from atlas.domain.market_data import MarketEvent, MarketEventType


class SimulatedMarketDataProvider:
    """Deterministic random-walk feed for local development and demos."""

    def __init__(self, *, events_per_second: float = 4, seed: int = 7) -> None:
        if events_per_second <= 0:
            raise ValueError("events_per_second must be positive")
        self._interval = 1 / events_per_second
        self._random = random.Random(seed)

    async def events(self, symbols: list[str]) -> AsyncIterator[MarketEvent]:
        if not symbols:
            raise ValueError("at least one symbol is required")

        normalized_symbols = [symbol.strip().upper() for symbol in symbols]
        prices = {
            symbol: Decimal(str(self._random.uniform(80, 500))) for symbol in normalized_symbols
        }
        sequence = 0

        while True:
            symbol = normalized_symbols[sequence % len(normalized_symbols)]
            movement = Decimal(str(self._random.uniform(-0.8, 0.8)))
            prices[symbol] = max(Decimal("0.01"), prices[symbol] + movement)
            mid = prices[symbol].quantize(Decimal("0.01"))
            spread = Decimal("0.02")
            now = datetime.now(UTC)

            if sequence % 2 == 0:
                event = MarketEvent(
                    event_type=MarketEventType.TRADE,
                    source="simulated",
                    symbol=symbol,
                    sequence=sequence,
                    occurred_at=now,
                    price=mid,
                    size=Decimal(self._random.randint(1, 500)),
                )
            else:
                event = MarketEvent(
                    event_type=MarketEventType.QUOTE,
                    source="simulated",
                    symbol=symbol,
                    sequence=sequence,
                    occurred_at=now,
                    bid_price=mid - spread,
                    bid_size=Decimal(self._random.randint(1, 500)),
                    ask_price=mid + spread,
                    ask_size=Decimal(self._random.randint(1, 500)),
                )

            yield event
            sequence += 1
            await asyncio.sleep(self._interval)
