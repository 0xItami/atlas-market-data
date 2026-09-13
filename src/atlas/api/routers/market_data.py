from __future__ import annotations

from fastapi import APIRouter, Depends, Path, Query

from atlas.api.dependencies import get_market_data_query_service
from atlas.application.market_data import MarketDataQueryService
from atlas.domain.market_data import MarketEvent

router = APIRouter(prefix="/v1/market-data", tags=["market data"])


@router.get("/events", response_model=list[MarketEvent])
async def latest_events(
    limit: int = Query(default=100, ge=1, le=1_000),
    service: MarketDataQueryService = Depends(get_market_data_query_service),
) -> list[MarketEvent]:
    return await service.latest_events(limit=limit)


@router.get("/{symbol}/events", response_model=list[MarketEvent])
async def recent_events(
    symbol: str = Path(min_length=1, max_length=32),
    limit: int = Query(default=100, ge=1, le=1_000),
    service: MarketDataQueryService = Depends(get_market_data_query_service),
) -> list[MarketEvent]:
    return await service.recent_events(symbol, limit=limit)
