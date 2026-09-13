from __future__ import annotations

import os
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from redis.asyncio import Redis
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from atlas.config import Settings
from atlas.db.base import Base
from atlas.domain.market_data import MarketEvent, MarketEventType
from atlas.infrastructure.redis import RedisMarketDataGateway
from atlas.infrastructure.repositories import SQLAlchemyMarketEventRepository

pytestmark = pytest.mark.integration


@pytest.fixture
def integration_urls() -> tuple[str, str]:
    database_url = os.getenv("ATLAS_TEST_DATABASE_URL")
    redis_url = os.getenv("ATLAS_TEST_REDIS_URL")
    if not database_url or not redis_url:
        pytest.skip("integration service URLs are not configured")
    database_name = make_url(database_url).database or ""
    if "test" not in database_name.lower():
        pytest.fail("ATLAS_TEST_DATABASE_URL must identify a dedicated test database")
    return database_url, redis_url


async def test_event_survives_stream_and_database_round_trip(
    integration_urls: tuple[str, str],
) -> None:
    database_url, redis_url = integration_urls
    engine = create_async_engine(database_url)
    redis = Redis.from_url(redis_url, decode_responses=True)
    settings = Settings(
        database_url=database_url,
        redis_url=redis_url,
        market_stream="atlas:test:events",
        market_consumer_group="atlas-test",
    )
    gateway = RedisMarketDataGateway(redis, settings)
    event = MarketEvent(
        event_type=MarketEventType.TRADE,
        source="integration",
        symbol="NVDA",
        sequence=1,
        occurred_at=datetime.now(UTC),
        price=Decimal("177.42"),
        size=Decimal("5"),
    )

    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)
        await redis.delete(settings.market_stream)
        await gateway.ensure_consumer_group()

        await gateway.append(event)
        streams = await gateway.read_group("integration-test")
        message_id, fields = streams[0][1][0]
        streamed_event = MarketEvent.model_validate_json(fields["event"])

        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with session_factory() as session:
            repository = SQLAlchemyMarketEventRepository(session)
            assert await repository.add(streamed_event) is True
            assert await repository.add(streamed_event) is False
            saved = await repository.recent("NVDA", limit=10)

        assert saved == [event]
        assert await gateway.acknowledge(message_id) == 1
    finally:
        await redis.delete(settings.market_stream)
        await redis.aclose()
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await engine.dispose()
