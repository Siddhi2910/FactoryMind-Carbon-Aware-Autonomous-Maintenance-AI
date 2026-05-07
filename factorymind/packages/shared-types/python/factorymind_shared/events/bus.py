from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import orjson
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from factorymind_shared.config import settings
from factorymind_shared.events.envelope import EventEnvelope

logger = logging.getLogger("factorymind.events.bus")


def _dumps(v: Any) -> bytes:
    return orjson.dumps(v, option=orjson.OPT_NON_STR_KEYS | orjson.OPT_NAIVE_UTC)


def _loads(b: bytes) -> Any:
    return orjson.loads(b)


def json_serializer(obj: Any) -> str | float:
    if isinstance(obj, UUID):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)


class EventBus:
    def __init__(self, client_id: str):
        self.client_id = client_id
        self._producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        if self._producer:
            return
        self._producer = AIOKafkaProducer(
            bootstrap_servers=settings.kafka_brokers_list,
            client_id=self.client_id,
            acks="all",
            linger_ms=5,
        )
        await self._producer.start()

    async def stop(self) -> None:
        if self._producer:
            await self._producer.stop()
            self._producer = None

    async def publish(self, envelope: EventEnvelope) -> None:
        if not self._producer:
            raise RuntimeError("EventBus not started")
        topic = envelope.topic
        try:
            payload = envelope.model_dump(mode="json")
            message = json.dumps(payload, default=json_serializer)
            await self._producer.send_and_wait(topic, message.encode("utf-8"))
            logger.info("[EventBus] Published to %s", topic)
        except Exception:
            logger.exception("[EventBus] Failed to publish to %s", topic)
            raise


async def consume(
    group_id: str,
    topics: list[str],
    handler: Callable[[EventEnvelope], asyncio.Future],
    *,
    client_id: str,
    concurrency: int = 8,
) -> None:
    consumer = AIOKafkaConsumer(
        *topics,
        bootstrap_servers=settings.kafka_brokers_list,
        group_id=group_id,
        client_id=client_id,
        enable_auto_commit=True,
        auto_offset_reset="earliest",
        value_deserializer=_loads,
        max_poll_records=200,
    )
    await consumer.start()
    sem = asyncio.Semaphore(concurrency)

    async def _run(envelope: EventEnvelope) -> None:
        async with sem:
            await handler(envelope)

    try:
        async for msg in consumer:
            env = EventEnvelope.model_validate(msg.value)
            asyncio.create_task(_run(env))
    finally:
        await consumer.stop()

