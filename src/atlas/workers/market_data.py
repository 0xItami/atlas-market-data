from __future__ import annotations

import asyncio
import socket
from contextlib import suppress

import structlog
from pydantic import ValidationError
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from atlas.config import Settings
from atlas.db.database import create_database_engine, create_session_factory
from atlas.domain.market_data import MarketEvent
from atlas.infrastructure.redis import RedisMarketDataGateway
from atlas.infrastructure.repositories import SQLAlchemyMarketEventRepository
from atlas.observability import MARKET_EVENTS_PROCESSED

logger = structlog.get_logger(__name__)


class MarketDataWorker:
    """Consumes the Redis stream with at-least-once delivery semantics."""

    def __init__(
        self,
        *,
        gateway: RedisMarketDataGateway,
        session_factory: async_sessionmaker[AsyncSession],
        consumer_name: str,
    ) -> None:
        self._gateway = gateway
        self._session_factory = session_factory
        self._consumer_name = consumer_name

    async def run_forever(self) -> None:
        await self._gateway.ensure_consumer_group()
        logger.info("market_data_worker_started", consumer=self._consumer_name)
        while True:
            streams = await self._gateway.read_group(self._consumer_name)
            for _, messages in streams:
                for message_id, fields in messages:
                    await self._process(message_id, fields)
            stale_messages = await self._gateway.claim_stale(self._consumer_name)
            for message_id, fields in stale_messages:
                await self._process(message_id, fields)

    async def _process(self, message_id: str, fields: dict[str, str]) -> None:
        try:
            event = MarketEvent.model_validate_json(fields["event"])
        except (KeyError, ValidationError) as error:
            logger.exception("invalid_market_event", message_id=message_id)
            MARKET_EVENTS_PROCESSED.labels("unknown", "unknown", "invalid").inc()
            await self._gateway.dead_letter(
                message_id=message_id,
                fields=fields,
                reason=type(error).__name__,
            )
            await self._gateway.acknowledge(message_id)
            return

        try:
            async with self._session_factory() as session:
                repository = SQLAlchemyMarketEventRepository(session)
                inserted = await repository.add(event)
            await self._gateway.publish(event)
            await self._gateway.acknowledge(message_id)
            result = "inserted" if inserted else "duplicate"
            MARKET_EVENTS_PROCESSED.labels(event.source, event.event_type.value, result).inc()
            logger.debug("market_event_processed", event_id=str(event.event_id), result=result)
        except Exception:
            MARKET_EVENTS_PROCESSED.labels(event.source, event.event_type.value, "failed").inc()
            logger.exception("market_event_processing_failed", event_id=str(event.event_id))
            await asyncio.sleep(1)


async def run_market_data_worker(settings: Settings) -> None:
    engine = create_database_engine(settings)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    gateway = RedisMarketDataGateway(redis, settings)
    worker = MarketDataWorker(
        gateway=gateway,
        session_factory=create_session_factory(engine),
        consumer_name=f"{socket.gethostname()}-{id(asyncio.current_task())}",
    )
    try:
        await worker.run_forever()
    finally:
        with suppress(Exception):
            await redis.aclose()
        await engine.dispose()
