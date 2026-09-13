from atlas.domain.market_data import MarketEventType
from atlas.infrastructure.providers.simulated import SimulatedMarketDataProvider


async def test_provider_alternates_trade_and_quote() -> None:
    provider = SimulatedMarketDataProvider(events_per_second=10_000, seed=1)
    events = provider.events(["aapl"])

    first = await anext(events)
    second = await anext(events)
    assert first.event_type is MarketEventType.TRADE
    assert second.event_type is MarketEventType.QUOTE
    assert first.symbol == second.symbol == "AAPL"
    assert second.bid_price is not None
    assert second.ask_price is not None
    assert second.bid_price < second.ask_price


async def test_same_seed_produces_same_initial_price() -> None:
    first_provider = SimulatedMarketDataProvider(events_per_second=10_000, seed=99)
    second_provider = SimulatedMarketDataProvider(events_per_second=10_000, seed=99)
    first_events = first_provider.events(["AAPL"])
    second_events = second_provider.events(["AAPL"])

    first = await anext(first_events)
    second = await anext(second_events)
    assert first.price == second.price
