from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from atlas.api.dependencies import get_market_gateway, get_session
from atlas.infrastructure.redis import RedisMarketDataGateway

router = APIRouter(prefix="/health", tags=["health"])


class LivenessResponse(BaseModel):
    status: Literal["ok"] = "ok"


class DependencyStatus(BaseModel):
    database: Literal["ok", "unavailable"]
    redis: Literal["ok", "unavailable"]


@router.get("/live", response_model=LivenessResponse)
async def liveness() -> LivenessResponse:
    return LivenessResponse()


@router.get("/ready", response_model=DependencyStatus)
async def readiness(
    response: Response,
    session: AsyncSession = Depends(get_session),
    market_gateway: RedisMarketDataGateway = Depends(get_market_gateway),
) -> DependencyStatus:
    database_status: Literal["ok", "unavailable"] = "ok"
    redis_status: Literal["ok", "unavailable"] = "ok"

    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        database_status = "unavailable"

    redis: Redis = market_gateway.client
    try:
        await redis.ping()
    except Exception:
        redis_status = "unavailable"

    if database_status != "ok" or redis_status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DependencyStatus(database=database_status, redis=redis_status)
