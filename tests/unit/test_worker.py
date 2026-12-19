from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from atlas.config import Settings
from atlas.domain.market_data import MarketEvent, MarketEventType
from atlas.workers.market_data import MarketDataWorker, run_market_data_worker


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


async def test_worker_leaves_a_failed_event_unacknowledged(monkeypatch: Any) -> None:
    gateway = AsyncMock()
    repository = AsyncMock()
    repository.add.side_effect = ConnectionRefusedError("database is down")
    pause = AsyncMock()
    monkeypatch.setattr(
        "atlas.workers.market_data.SQLAlchemyMarketEventRepository",
        lambda session: repository,
    )
    monkeypatch.setattr("atlas.workers.market_data.asyncio.sleep", pause)
    worker = MarketDataWorker(
        gateway=gateway,
        session_factory=cast(async_sessionmaker[AsyncSession], FakeSessionFactory()),
        consumer_name="test",
    )

    await worker._process("1-0", {"event": trade().model_dump_json()})

    gateway.publish.assert_not_called()
    gateway.acknowledge.assert_not_called()
    pause.assert_awaited_once()


async def test_worker_handles_new_and_abandoned_messages(monkeypatch: Any) -> None:
    class StopWorkerError(Exception):
        pass

    gateway = AsyncMock()
    gateway.read_group.side_effect = [[("stream", [("2-0", {"event": "new"})])], StopWorkerError]
    gateway.claim_stale.return_value = [("1-0", {"event": "abandoned"})]
    worker = MarketDataWorker(
        gateway=gateway,
        session_factory=cast(async_sessionmaker[AsyncSession], FakeSessionFactory()),
        consumer_name="test",
    )
    process = AsyncMock()
    monkeypatch.setattr(worker, "_process", process)

    with pytest.raises(StopWorkerError):
        await worker.run_forever()

    gateway.ensure_consumer_group.assert_awaited_once_with()
    assert [call.args[0] for call in process.await_args_list] == ["2-0", "1-0"]


async def test_worker_process_closes_connections_when_it_stops(monkeypatch: Any) -> None:
    redis, engine = AsyncMock(), AsyncMock()
    monkeypatch.setattr("atlas.workers.market_data.Redis.from_url", lambda *_, **__: redis)
    monkeypatch.setattr("atlas.workers.market_data.create_database_engine", lambda _: engine)
    redis.xgroup_create.side_effect = ConnectionRefusedError("redis is down")

    with pytest.raises(ConnectionRefusedError):
        await run_market_data_worker(Settings())

    redis.aclose.assert_awaited_once_with()
    engine.dispose.assert_awaited_once_with()
