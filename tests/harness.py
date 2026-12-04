"""Môi trường kiểm thử trong tiến trình: SQLite cho từng hệ thống, broker giả định tuyến theo topology thật, Consumer thật."""
import json
from collections import defaultdict, deque

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import StaticPool

from common.amqp import Consumer, TransientError
from common.db import make_session_factory

ROUTES = [  # (exchange, tiền tố routing key) -> queue, đúng topology Bước 5
    ("academic.events", "registration.", "il.registration.in"),
    ("integration.out", "finance.registration", "finance.registration.in"),
    ("finance.events", "receivable.created", "il.receivable.in"),
    ("integration.out", "notification.receivable", "notification.receivable.in"),
    ("notification.events", "notification.", "il.notification.result.in"),
    ("integration.log", "transaction.step", "il.log.in"),
]
RETRY_QUEUES = {"il.registration.in", "finance.registration.in", "il.receivable.in",
                "notification.receivable.in", "il.notification.result.in"}


class FakeMessage:
    def __init__(self, body: bytes, headers: dict | None = None) -> None:
        self.body, self.headers = body, dict(headers or {})
        self.acked = self.nacked = False

    async def ack(self) -> None:
        self.acked = True

    async def nack(self, requeue: bool = True) -> None:
        self.nacked = True


class FakeDefaultExchange:
    def __init__(self, bus: "Bus") -> None:
        self.bus = bus

    async def publish(self, message, routing_key: str) -> None:
        self.bus.default_publish(routing_key, FakeMessage(message.body, message.headers))


class FakeChannel:
    def __init__(self, bus: "Bus") -> None:
        self.default_exchange = FakeDefaultExchange(bus)


class Bus:
    """Broker giả: queue chính, queue retry (giải phóng thủ công thay cho TTL), DLQ."""

    def __init__(self) -> None:
        self.queues = defaultdict(deque)
        self.retry = defaultdict(list)
        self.dlq = defaultdict(list)
        self.down: set[str] = set()
        self.consumers: dict[str, Consumer] = {}
        self.published: list[tuple[str, str, dict]] = []

    def route(self, exchange: str, routing_key: str, message: FakeMessage) -> None:
        for ex, prefix, queue in ROUTES:
            if ex == exchange and routing_key.startswith(prefix):
                self.queues[queue].append(message)

    def default_publish(self, routing_key: str, message: FakeMessage) -> None:
        if routing_key.endswith(".dlq"):
            self.dlq[routing_key[:-4]].append(message)
        elif ".retry." in routing_key:
            self.retry[routing_key.split(".retry.")[0]].append(message)
        else:
            self.queues[routing_key].append(message)

    async def publish(self, exchange: str, routing_key: str, envelope: dict) -> None:
        self.published.append((exchange, routing_key, envelope))
        self.route(exchange, routing_key, FakeMessage(json.dumps(envelope).encode()))

    def release_retries(self) -> int:
        """Mô phỏng hết TTL của queue retry: trả message về queue chính."""
        moved = 0
        for queue, messages in list(self.retry.items()):
            while messages:
                self.queues[queue].append(messages.pop(0))
                moved += 1
        return moved

    def replay_dlq(self, queue: str) -> int:
        count = 0
        while self.dlq[queue]:
            old = self.dlq[queue].pop(0)
            headers = {k: v for k, v in old.headers.items() if not k.startswith("x-error")}
            headers["x-attempt"] = 0
            self.queues[queue].append(FakeMessage(old.body, headers))
            count += 1
        return count

    async def drain(self, include_retries: bool = False, limit: int = 1000) -> None:
        for _ in range(limit):
            progressed = False
            for name, consumer in self.consumers.items():
                if name in self.down or not self.queues[name]:
                    continue
                await consumer.process(self.queues[name].popleft())
                progressed = True
            if not progressed:
                if include_retries and self.release_retries():
                    continue
                return
        raise AssertionError("drain không dừng")


class FlakyOnce:
    """Bọc handler để ném TransientError `times` lần đầu."""

    def __init__(self, inner, times: int) -> None:
        self.inner, self.times, self.calls = inner, times, 0

    async def __call__(self, envelope: dict) -> None:
        self.calls += 1
        if self.calls <= self.times:
            raise TransientError()
        await self.inner(envelope)


async def make_sf():
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    return engine, make_session_factory(engine)
