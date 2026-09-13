from datetime import UTC, datetime
from decimal import Decimal

from atlas.application.market_data import MarketDataIngestionService, MarketDataQueryService
from atlas.domain.market_data import MarketEvent, MarketEventType


def trade() -> MarketEvent:
    return MarketEvent(
        event_type=MarketEventType.TRADE,
        source="test",
        symbol="AAPL",
        sequence=1,
        occurred_at=datetime.now(UTC),
        price=Decimal("100"),
        size=Decimal("1"),
    )


class RecordingQueue:
    def __init__(self) -> None:
        self.event: MarketEvent | None = None

    async def append(self, event: MarketEvent) -> str:
        self.event = event
        return "1-0"


class RecordingRepository:
    def __init__(self) -> None:
        self.request: tuple[str, int] | None = None

    async def add(self, event: MarketEvent) -> bool:
        return True

    async def recent(self, symbol: str, *, limit: int) -> list[MarketEvent]:
        self.request = symbol, limit
        return [trade()]

    async def latest(self, *, limit: int) -> list[MarketEvent]:
        self.request = "*", limit
        return [trade()]


async def test_ingestion_delegates_to_durable_queue() -> None:
    queue = RecordingQueue()
    service = MarketDataIngestionService(queue)
    event = trade()

    assert await service.ingest(event) == "1-0"
    assert queue.event == event


async def test_query_normalizes_symbol() -> None:
    repository = RecordingRepository()
    service = MarketDataQueryService(repository)

    events = await service.recent_events(" aapl ", limit=5)

    assert len(events) == 1
    assert events[0].symbol == "AAPL"
    assert repository.request == ("AAPL", 5)


async def test_latest_query_is_not_scoped_to_a_symbol() -> None:
    repository = RecordingRepository()
    service = MarketDataQueryService(repository)

    events = await service.latest_events(limit=3)

    assert len(events) == 1
    assert repository.request == ("*", 3)
