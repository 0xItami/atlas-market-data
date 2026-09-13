from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast
from unittest.mock import AsyncMock

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from atlas.domain.market_data import MarketEvent, MarketEventType
from atlas.workers.market_data import MarketDataWorker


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


class FakeSessionFactory:
    def __call__(self) -> FakeSessionFactory:
        return self

    async def __aenter__(self) -> object:
        return object()

    async def __aexit__(self, *args: Any) -> None:
        return None


async def test_worker_persists_publishes_then_acknowledges(monkeypatch: Any) -> None:
    gateway = AsyncMock()
    repository = AsyncMock()
    repository.add.return_value = True
    monkeypatch.setattr(
        "atlas.workers.market_data.SQLAlchemyMarketEventRepository",
        lambda session: repository,
    )
    worker = MarketDataWorker(
        gateway=gateway,
        session_factory=cast(async_sessionmaker[AsyncSession], FakeSessionFactory()),
        consumer_name="test",
    )
    event = trade()

    await worker._process("1-0", {"event": event.model_dump_json()})

    repository.add.assert_awaited_once_with(event)
    gateway.publish.assert_awaited_once_with(event)
    gateway.acknowledge.assert_awaited_once_with("1-0")


async def test_worker_acknowledges_poison_message() -> None:
    gateway = AsyncMock()
    worker = MarketDataWorker(
        gateway=gateway,
        session_factory=cast(async_sessionmaker[AsyncSession], FakeSessionFactory()),
        consumer_name="test",
    )

    await worker._process("bad-1", {"event": "not-json"})

    gateway.dead_letter.assert_awaited_once_with(
        message_id="bad-1",
        fields={"event": "not-json"},
        reason="ValidationError",
    )
    gateway.acknowledge.assert_awaited_once_with("bad-1")
    gateway.publish.assert_not_called()
