from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from atlas.api.routers import health, market_data, websocket
from atlas.config import Settings, get_settings
from atlas.db.database import create_database_engine, create_session_factory
from atlas.infrastructure.redis import RedisMarketDataGateway
from atlas.logging import configure_logging
from atlas.observability import RequestObservabilityMiddleware, metrics_response

logger = structlog.get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    runtime_settings = settings or get_settings()
    configure_logging(
        log_level=runtime_settings.log_level,
        json_logs=runtime_settings.environment != "local",
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_database_engine(runtime_settings)
        redis = Redis.from_url(runtime_settings.redis_url, decode_responses=True)
        app.state.settings = runtime_settings
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.market_gateway = RedisMarketDataGateway(redis, runtime_settings)
        logger.info("application_started", environment=runtime_settings.environment)
        try:
            yield
        finally:
            await redis.aclose()
            await engine.dispose()
            logger.info("application_stopped")

    app = FastAPI(
        title="Atlas Market Data",
        version="0.1.0",
        summary="Durable market-data ingestion, history, and live delivery.",
        lifespan=lifespan,
        docs_url="/docs" if not runtime_settings.is_production else None,
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=runtime_settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Request-ID"],
    )
    app.add_middleware(RequestObservabilityMiddleware)

    app.include_router(health.router)
    app.include_router(market_data.router)
    app.include_router(websocket.router)
    app.add_api_route("/metrics", metrics_response, methods=["GET"], include_in_schema=False)

    return app


app = create_app()
