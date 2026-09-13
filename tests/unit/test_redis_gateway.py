from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from redis.exceptions import ResponseError

from atlas.config import Settings
from atlas.domain.market_data import MarketEvent, MarketEventType
from atlas.infrastructure.redis import RedisMarketDataGateway


def trade() -> MarketEvent:
    return MarketEvent(
        event_type=MarketEventType.TRADE,
        source="test",
        symbol="AAPL",
        sequence=1,
        occurred_at=datetime.now(UTC),
        price=Decimal("100"),
        size=Decimal("2"),
    )


async def test_append_uses_bounded_stream() -> None:
    redis = AsyncMock()
    redis.xadd.return_value = "1-0"
    settings = Settings(stream_max_length=123)
    gateway = RedisMarketDataGateway(redis, settings)

    message_id = await gateway.append(trade())

    assert message_id == "1-0"
    redis.xadd.assert_awaited_once()
    _, fields = redis.xadd.call_args.args
    assert "event" in fields
    assert redis.xadd.call_args.kwargs == {"maxlen": 123, "approximate": True}


async def test_acknowledge_skips_empty_batch() -> None:
    redis = AsyncMock()
    gateway = RedisMarketDataGateway(redis, Settings())

    acknowledged = await gateway.acknowledge()

    assert acknowledged == 0
    redis.xack.assert_not_called()


async def test_publish_and_acknowledge_delegate_to_redis() -> None:
    redis = AsyncMock()
    redis.xack.return_value = 1
    gateway = RedisMarketDataGateway(redis, Settings())
    event = trade()

    await gateway.publish(event)
    acknowledged = await gateway.acknowledge("1-0")

    redis.publish.assert_awaited_once()
    assert acknowledged == 1


async def test_existing_consumer_group_is_safe_to_reuse() -> None:
    redis = AsyncMock()
    redis.xgroup_create.side_effect = ResponseError("BUSYGROUP Consumer Group name already exists")
    gateway = RedisMarketDataGateway(redis, Settings())

    await gateway.ensure_consumer_group()

    redis.xgroup_create.assert_awaited_once()


async def test_unexpected_consumer_group_error_is_raised() -> None:
    redis = AsyncMock()
    redis.xgroup_create.side_effect = ResponseError("ERR invalid stream")
    gateway = RedisMarketDataGateway(redis, Settings())

    with pytest.raises(ResponseError, match="invalid stream"):
        await gateway.ensure_consumer_group()


async def test_read_group_decodes_redis_response() -> None:
    redis = AsyncMock()
    redis.xreadgroup.return_value = [(b"events", [(b"1-0", {b"event": b"payload"})])]
    gateway = RedisMarketDataGateway(redis, Settings(worker_batch_size=7))

    result = await gateway.read_group("worker-1")

    assert result == [("events", [("1-0", {"event": "payload"})])]


async def test_claim_stale_decodes_claimed_messages() -> None:
    redis = AsyncMock()
    redis.xautoclaim.return_value = [b"0-0", [(b"1-0", {b"event": b"payload"})], []]
    gateway = RedisMarketDataGateway(redis, Settings(worker_pending_idle_milliseconds=123))

    result = await gateway.claim_stale("worker-1")

    assert result == [("1-0", {"event": "payload"})]
    assert redis.xautoclaim.call_args.kwargs["min_idle_time"] == 123


async def test_dead_letter_preserves_original_message_context() -> None:
    redis = AsyncMock()
    redis.xadd.return_value = b"2-0"
    settings = Settings(market_dead_letter_stream="dead")
    gateway = RedisMarketDataGateway(redis, settings)

    dead_letter_id = await gateway.dead_letter(
        message_id="1-0", fields={"event": "invalid"}, reason="ValidationError"
    )

    assert dead_letter_id == "2-0"
    assert redis.xadd.call_args.args == (
        "dead",
        {
            "original_message_id": "1-0",
            "reason": "ValidationError",
            "event": "invalid",
        },
    )


def test_stream_response_decodes_bytes() -> None:
    decoded = RedisMarketDataGateway._decode_stream_response(
        [(b"stream", [(b"1-0", {b"event": b"payload"})])]
    )

    assert decoded == [("stream", [("1-0", {"event": "payload"})])]
