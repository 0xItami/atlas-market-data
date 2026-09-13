from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from atlas.infrastructure.redis import RedisMarketDataGateway

router = APIRouter(tags=["market data"])


@router.websocket("/v1/stream/market-data")
async def market_data_stream(
    websocket: WebSocket,
    symbols: str = Query(min_length=1, max_length=512),
) -> None:
    requested_symbols = {value.strip().upper() for value in symbols.split(",") if value.strip()}
    if not requested_symbols or len(requested_symbols) > 25:
        await websocket.close(code=1008, reason="request between 1 and 25 symbols")
        return

    await websocket.accept()
    gateway: RedisMarketDataGateway = websocket.app.state.market_gateway
    try:
        async with gateway.subscription() as events:
            async for event in events:
                if event.symbol in requested_symbols:
                    await websocket.send_text(event.model_dump_json())
    except WebSocketDisconnect:
        return
