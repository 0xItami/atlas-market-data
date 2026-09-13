from __future__ import annotations

from collections.abc import AsyncIterator
from typing import cast

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from atlas.application.market_data import MarketDataQueryService
from atlas.config import Settings
from atlas.infrastructure.redis import RedisMarketDataGateway
from atlas.infrastructure.repositories import (
    SQLAlchemyMarketEventRepository,
)


def get_runtime_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session


def get_market_gateway(request: Request) -> RedisMarketDataGateway:
    return cast(RedisMarketDataGateway, request.app.state.market_gateway)


def get_market_data_query_service(
    session: AsyncSession = Depends(get_session),
) -> MarketDataQueryService:
    return MarketDataQueryService(SQLAlchemyMarketEventRepository(session))
