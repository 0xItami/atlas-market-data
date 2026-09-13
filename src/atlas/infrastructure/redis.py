from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import ResponseError
from redis.typing import EncodableT

from atlas.config import Settings
from atlas.domain.market_data import MarketEvent


class RedisMarketDataGateway:
    """Durable stream transport plus low-latency WebSocket fan-out."""

    def __init__(self, client: Redis, settings: Settings) -> None:
        self.client = client
        self.settings = settings

    async def append(self, event: MarketEvent) -> str:
        message_id = await self.client.xadd(
            self.settings.market_stream,
            {"event": event.model_dump_json()},
            maxlen=self.settings.stream_max_length,
            approximate=True,
        )
        return self._decode(message_id)

    async def publish(self, event: MarketEvent) -> None:
        await self.client.publish(self.settings.market_channel, event.model_dump_json())

    async def ensure_consumer_group(self) -> None:
        try:
            await self.client.xgroup_create(
                self.settings.market_stream,
                self.settings.market_consumer_group,
                id="0",
                mkstream=True,
            )
        except ResponseError as error:
            if "BUSYGROUP" not in str(error):
                raise

    async def read_group(
        self, consumer_name: str
    ) -> list[tuple[str, list[tuple[str, dict[str, str]]]]]:
        raw = await self.client.xreadgroup(
            groupname=self.settings.market_consumer_group,
            consumername=consumer_name,
            streams={self.settings.market_stream: ">"},
            count=self.settings.worker_batch_size,
            block=self.settings.worker_block_milliseconds,
        )
        return self._decode_stream_response(raw)

    async def acknowledge(self, *message_ids: str) -> int:
        if not message_ids:
            return 0
        return int(
            await self.client.xack(
                self.settings.market_stream,
                self.settings.market_consumer_group,
                *message_ids,
            )
        )

    async def claim_stale(self, consumer_name: str) -> list[tuple[str, dict[str, str]]]:
        response = await self.client.xautoclaim(
            self.settings.market_stream,
            self.settings.market_consumer_group,
            consumer_name,
            min_idle_time=self.settings.worker_pending_idle_milliseconds,
            start_id="0-0",
            count=self.settings.worker_batch_size,
        )
        messages = response[1]
        return [
            (
                self._decode(message_id),
                {self._decode(key): self._decode(value) for key, value in fields.items()},
            )
            for message_id, fields in messages
        ]

    async def dead_letter(self, *, message_id: str, fields: dict[str, str], reason: str) -> str:
        payload: dict[EncodableT, EncodableT] = {
            "original_message_id": message_id,
            "reason": reason,
        }
        payload.update(fields)
        dead_letter_id = await self.client.xadd(
            self.settings.market_dead_letter_stream,
            payload,
            maxlen=self.settings.stream_max_length,
            approximate=True,
        )
        return self._decode(dead_letter_id)

    @asynccontextmanager
    async def subscription(self) -> AsyncIterator[AsyncIterator[MarketEvent]]:
        pubsub = self.client.pubsub()
        await pubsub.subscribe(self.settings.market_channel)

        async def events() -> AsyncIterator[MarketEvent]:
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue
                yield MarketEvent.model_validate_json(message["data"])

        try:
            yield events()
        finally:
            await pubsub.unsubscribe(self.settings.market_channel)
            await pubsub.aclose()  # type: ignore[no-untyped-call]

    @staticmethod
    def _decode(value: Any) -> str:
        return value.decode() if isinstance(value, bytes) else str(value)

    @classmethod
    def _decode_stream_response(
        cls, response: Any
    ) -> list[tuple[str, list[tuple[str, dict[str, str]]]]]:
        decoded: list[tuple[str, list[tuple[str, dict[str, str]]]]] = []
        for stream_name, messages in response:
            decoded_messages: list[tuple[str, dict[str, str]]] = []
            for message_id, fields in messages:
                decoded_fields = {
                    cls._decode(key): cls._decode(value) for key, value in fields.items()
                }
                decoded_messages.append((cls._decode(message_id), decoded_fields))
            decoded.append((cls._decode(stream_name), decoded_messages))
        return decoded
