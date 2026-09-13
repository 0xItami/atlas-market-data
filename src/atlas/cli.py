from __future__ import annotations

import asyncio
from typing import Annotated

import structlog
import typer
from redis.asyncio import Redis

from atlas.application.market_data import MarketDataIngestionService
from atlas.config import get_settings
from atlas.infrastructure.providers.simulated import SimulatedMarketDataProvider
from atlas.infrastructure.redis import RedisMarketDataGateway
from atlas.logging import configure_logging
from atlas.workers.market_data import run_market_data_worker

app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)
logger = structlog.get_logger(__name__)


def configure_process() -> None:
    settings = get_settings()
    configure_logging(
        log_level=settings.log_level,
        json_logs=settings.environment != "local",
    )


@app.command()
def worker() -> None:
    """Persist streamed market events and publish them to live subscribers."""

    configure_process()
    asyncio.run(run_market_data_worker(get_settings()))


@app.command("ingest-simulated")
def ingest_simulated(
    symbols: Annotated[list[str], typer.Argument(help="Symbols to simulate.")],
    events_per_second: Annotated[
        float, typer.Option("--events-per-second", min=0.1, max=1_000)
    ] = 4,
    seed: Annotated[int, typer.Option(help="Seed for deterministic price movement.")] = 7,
) -> None:
    """Publish an endless deterministic feed for local development."""

    configure_process()
    asyncio.run(_ingest_simulated(symbols, events_per_second, seed))


async def _ingest_simulated(symbols: list[str], events_per_second: float, seed: int) -> None:
    settings = get_settings()
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    gateway = RedisMarketDataGateway(redis, settings)
    service = MarketDataIngestionService(gateway)
    provider = SimulatedMarketDataProvider(events_per_second=events_per_second, seed=seed)
    logger.info("simulated_feed_started", symbols=symbols, events_per_second=events_per_second)
    try:
        async for event in provider.events(symbols):
            await service.ingest(event)
    finally:
        await redis.aclose()
