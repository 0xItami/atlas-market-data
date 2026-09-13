from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from atlas.api.dependencies import (
    get_market_data_query_service,
    get_market_gateway,
    get_session,
)
from atlas.api.main import create_app
from atlas.config import Settings
from atlas.domain.market_data import MarketEvent, MarketEventType


def trade() -> MarketEvent:
    return MarketEvent(
        event_type=MarketEventType.TRADE,
        source="test",
        symbol="AAPL",
        sequence=1,
        occurred_at=datetime.now(UTC),
        price=Decimal("100"),
        size=Decimal("1"),
    )


class StubMarketDataService:
    async def recent_events(self, symbol: str, *, limit: int) -> list[MarketEvent]:
        return [trade().model_copy(update={"symbol": symbol.upper()})][:limit]


class StubSubscriptionGateway:
    @asynccontextmanager
    async def subscription(self) -> AsyncIterator[AsyncIterator[MarketEvent]]:
        async def events() -> AsyncIterator[MarketEvent]:
            yield trade()

        yield events()


class StubDependency:
    def __init__(self, *, available: bool) -> None:
        self.available = available

    async def execute(self, statement: object) -> None:
        if not self.available:
            raise ConnectionError("unavailable")

    async def ping(self) -> bool:
        if not self.available:
            raise ConnectionError("unavailable")
        return True


class StubHealthGateway:
    def __init__(self, *, available: bool) -> None:
        self.client = StubDependency(available=available)


def session_override(*, available: bool):  # type: ignore[no-untyped-def]
    async def dependency():  # type: ignore[no-untyped-def]
        yield StubDependency(available=available)

    return dependency


def test_liveness_and_request_id() -> None:
    with TestClient(create_app(Settings(environment="test"))) as client:
        response = client.get("/health/live", headers={"X-Request-ID": "known-request"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"] == "known-request"


def test_historical_market_data_endpoint() -> None:
    app = create_app(Settings(environment="test"))
    app.dependency_overrides[get_market_data_query_service] = lambda: StubMarketDataService()

    with TestClient(app) as client:
        response = client.get("/v1/market-data/aapl/events?limit=1")

    assert response.status_code == 200
    assert response.json()[0]["symbol"] == "AAPL"


def test_websocket_delivers_live_market_data() -> None:
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        app.state.market_gateway = StubSubscriptionGateway()
        with client.websocket_connect("/v1/stream/market-data?symbols=AAPL") as socket:
            payload = socket.receive_json()

    assert payload["event_type"] == "trade"
    assert payload["symbol"] == "AAPL"


def test_websocket_rejects_more_than_twenty_five_symbols() -> None:
    app = create_app(Settings(environment="test"))
    symbols = ",".join(f"S{index}" for index in range(26))

    with (
        TestClient(app) as client,
        pytest.raises(WebSocketDisconnect) as error,
        client.websocket_connect(f"/v1/stream/market-data?symbols={symbols}"),
    ):
        pass

    assert error.value.code == 1008


@pytest.mark.parametrize(
    ("available", "expected_status", "expected_value"),
    [(True, 200, "ok"), (False, 503, "unavailable")],
)
def test_readiness_reports_dependency_state(
    available: bool, expected_status: int, expected_value: str
) -> None:
    app = create_app(Settings(environment="test"))
    app.dependency_overrides[get_session] = session_override(available=available)
    app.dependency_overrides[get_market_gateway] = lambda: StubHealthGateway(available=available)

    with TestClient(app) as client:
        response = client.get("/health/ready")

    assert response.status_code == expected_status
    assert response.json() == {"database": expected_value, "redis": expected_value}
