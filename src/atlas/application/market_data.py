from __future__ import annotations

from atlas.application.ports import MarketEventQueue, MarketEventRepository
from atlas.domain.market_data import MarketEvent


class MarketDataIngestionService:
    """Places normalized provider events onto the durable processing stream."""

    def __init__(self, queue: MarketEventQueue) -> None:
        self._queue = queue

    async def ingest(self, event: MarketEvent) -> str:
        return await self._queue.append(event)


class MarketDataQueryService:
    def __init__(self, repository: MarketEventRepository) -> None:
        self._repository = repository

    async def recent_events(self, symbol: str, *, limit: int) -> list[MarketEvent]:
        return await self._repository.recent(symbol.strip().upper(), limit=limit)

    async def latest_events(self, *, limit: int) -> list[MarketEvent]:
        return await self._repository.latest(limit=limit)
