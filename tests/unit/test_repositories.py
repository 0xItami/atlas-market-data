from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from atlas.db.models import MarketEventRecord
from atlas.domain.market_data import MarketEvent, MarketEventType
from atlas.infrastructure.repositories import SQLAlchemyMarketEventRepository


def market_event() -> MarketEvent:
    return MarketEvent(
        event_type=MarketEventType.TRADE,
        source="test",
        symbol="AAPL",
        sequence=1,
        occurred_at=datetime.now(UTC),
        price=Decimal("100"),
        size=Decimal("1"),
    )


class ExecuteResult:
    def scalar_one_or_none(self) -> object:
        return object()


class ScalarCollection:
    def __init__(self, values: list[object]) -> None:
        self.values = values

    def all(self) -> list[object]:
        return self.values


class FakeSession:
    def __init__(self, event: MarketEvent) -> None:
        self.record = MarketEventRecord(**event.model_dump(mode="python"))
        self.commits = 0

    async def execute(self, statement: object) -> ExecuteResult:
        return ExecuteResult()

    async def scalars(self, statement: object) -> ScalarCollection:
        return ScalarCollection([self.record])

    async def commit(self) -> None:
        self.commits += 1


async def test_repository_adds_and_queries_domain_events() -> None:
    event = market_event()
    session = FakeSession(event)
    repository = SQLAlchemyMarketEventRepository(cast(AsyncSession, session))

    inserted = await repository.add(event)
    recent = await repository.recent("AAPL", limit=10)

    assert inserted is True
    assert recent == [event]
    assert session.commits == 1
