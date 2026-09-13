from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from atlas.domain.market_data import MarketEvent


class MarketEventQueue(Protocol):
    async def append(self, event: MarketEvent) -> str: ...


class MarketEventPublisher(Protocol):
    async def publish(self, event: MarketEvent) -> None: ...


class MarketEventRepository(Protocol):
    async def add(self, event: MarketEvent) -> bool: ...

    async def recent(self, symbol: str, *, limit: int) -> list[MarketEvent]: ...

    async def latest(self, *, limit: int) -> list[MarketEvent]: ...


class MarketDataProvider(Protocol):
    def events(self, symbols: list[str]) -> AsyncIterator[MarketEvent]: ...
