from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from typer.testing import CliRunner

from atlas.cli import app
from atlas.domain.market_data import MarketEvent

runner = CliRunner()


def test_worker_command_runs_the_persistence_worker(monkeypatch: Any) -> None:
    run_worker = AsyncMock()
    monkeypatch.setattr("atlas.cli.run_market_data_worker", run_worker)

    result = runner.invoke(app, ["worker"])

    assert result.exit_code == 0
    run_worker.assert_awaited_once()


def test_ingest_command_publishes_the_feed_and_closes_redis(monkeypatch: Any) -> None:
    redis = AsyncMock()
    published: list[str] = []

    async def xadd(stream: str, fields: dict[str, str], **_: Any) -> str:
        published.append(MarketEvent.model_validate_json(fields["event"]).symbol)
        if len(published) == 3:
            raise ConnectionError("stop the endless feed")
        return "1-0"

    redis.xadd.side_effect = xadd
    monkeypatch.setattr("atlas.cli.Redis.from_url", lambda *_, **__: redis)

    result = runner.invoke(app, ["ingest-simulated", "aapl", "MSFT", "--events-per-second", "1000"])

    assert isinstance(result.exception, ConnectionError)
    assert published == ["AAPL", "MSFT", "AAPL"]
    redis.aclose.assert_awaited_once_with()
