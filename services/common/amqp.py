"""Kết nối AMQP, publisher có xác nhận, consumer có retry theo độ trễ tăng dần và DLQ (MR-01, MR-02)."""
import asyncio
import json
import os

import aio_pika
from aio_pika import DeliveryMode, Message

from common.logging import get_logger

log = get_logger("amqp")
RETRY_MAX = int(os.environ.get("RETRY_MAX", "3"))
PREFETCH = int(os.environ.get("PREFETCH", "20"))
CONFIRM_TIMEOUT_S = float(os.environ.get("AMQP_CONFIRM_TIMEOUT_S", "5"))


class TransientError(Exception):
    """Lỗi tạm thời: retry theo CFG-04."""


class BusinessError(Exception):
    """Lỗi nghiệp vụ hoặc sai hợp đồng: DLQ ngay, không retry."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


async def connect() -> aio_pika.abc.AbstractRobustConnection:
    tls = os.environ.get("AMQP_TLS", "false") == "true"
    port = 5671 if tls else int(os.environ.get("AMQP_PORT", "5672"))
    url = (f"{'amqps' if tls else 'amqp'}://{os.environ['AMQP_USER']}:{os.environ['AMQP_PASSWORD']}"
           f"@{os.environ['AMQP_HOST']}:{port}/")
    for attempt in range(30):
        try:
            return await aio_pika.connect_robust(url)
        except Exception:
            if attempt == 29:
                raise
            await asyncio.sleep(1)
    raise RuntimeError("unreachable")


class Publisher:
    """Publish có publisher confirm; dùng chung một kênh."""

    def __init__(self) -> None:
        self.connection = None
        self.channel = None

    async def start(self) -> None:
        self.connection = await connect()
        self.channel = await self.connection.channel(publisher_confirms=True)

    async def publish(self, exchange: str, routing_key: str, envelope: dict) -> None:
        target = await self.channel.get_exchange(exchange, ensure=False)
        message = Message(json.dumps(envelope).encode(), delivery_mode=DeliveryMode.PERSISTENT,
                          content_type="application/json")
        await asyncio.wait_for(target.publish(message, routing_key=routing_key, mandatory=True),
                               timeout=CONFIRM_TIMEOUT_S)

    async def close(self) -> None:
        if self.connection:
            await self.connection.close()


async def step_logged(publisher, source: str, transaction_id: str, event_id: str, event_type: str, step: str,
                      result: str = "OK", *, error_category: str | None = None, error_code: str | None = None,
                      attempt: int = 0) -> None:
    """Phát StepLogged (EV-06) tới Integration Layer; lỗi ghi log không làm hỏng luồng nghiệp vụ."""
    from common.envelope import fmt_ts, make_envelope, now_utc
    payload = {"sourceSystem": source, "sourceEventId": event_id, "sourceType": event_type, "step": step,
               "result": result, "attemptCount": attempt, "loggedAt": fmt_ts(now_utc())}
    if error_category:
        payload["errorCategory"] = error_category
    if error_code:
        payload["errorCode"] = error_code
    try:
        await publisher.publish("integration.log", "transaction.step",
                                make_envelope("StepLogged", transaction_id, payload,
                                              event_id=f"{event_id}-L-{step}-{attempt}"))
    except Exception as error:  # noqa: BLE001
        log.warning("step_log_failed", step=step, error=type(error).__name__)


class Consumer:
    """Consume một queue: ack thủ công, retry bằng queue TTL, DLQ kèm header lý do."""

    def __init__(self, channel, queue_name: str, handler, *, retry: bool = True, on_retry=None, on_dlq=None):
        self.channel, self.queue_name, self.handler = channel, queue_name, handler
        self.retry, self.on_retry, self.on_dlq = retry, on_retry, on_dlq
        self.tasks: set[asyncio.Task] = set()
        self.queue = None
        self.tag = None

    async def start(self) -> None:
        await self.channel.set_qos(prefetch_count=PREFETCH)
        self.queue = await self.channel.get_queue(self.queue_name, ensure=False)  # queue do broker-init tạo
        self.tag = await self.queue.consume(self._on_message)

    async def _on_message(self, message) -> None:
        task = asyncio.create_task(self.process(message))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def stop(self, grace_s: float = 30.0) -> None:
        if self.queue is not None and self.tag is not None:
            await self.queue.cancel(self.tag)
        if self.tasks:
            await asyncio.wait(self.tasks, timeout=grace_s)

    async def _republish(self, routing_key: str, message, headers: dict) -> None:
        out = Message(body=message.body, delivery_mode=DeliveryMode.PERSISTENT, content_type="application/json",
                      headers={**(message.headers or {}), **headers})
        # Exchange mặc định, routing key là tên queue; await trả về sau publisher confirm
        await self.channel.default_exchange.publish(out, routing_key=routing_key)

    async def _hook(self, hook, *args) -> None:
        if hook is None:
            return
        try:
            await hook(*args)
        except Exception as error:  # noqa: BLE001
            log.warning("hook_failed", queue=self.queue_name, error=type(error).__name__)

    async def _dead_letter(self, message, envelope, attempt: int, category: str, code: str) -> None:
        await self._republish(f"{self.queue_name}.dlq", message,
                              {"x-error-category": category, "x-error-code": code, "x-attempt": attempt})
        await self._hook(self.on_dlq, envelope, attempt, category, code)

    async def process(self, message) -> None:
        attempt = int((message.headers or {}).get("x-attempt", 0))
        envelope = None
        try:
            try:
                envelope = json.loads(message.body)
            except ValueError:
                await self._dead_letter(message, None, attempt, "BUSINESS", "BAD_JSON")
                await message.ack()
                return
            try:
                await self.handler(envelope)
            except BusinessError as error:
                await self._dead_letter(message, envelope, attempt, "BUSINESS", error.code)
            except Exception as error:  # TransientError và lỗi không xác định được coi là tạm thời
                if not self.retry:
                    log.warning("handler_failed_requeue", queue=self.queue_name, error=type(error).__name__)
                    await asyncio.sleep(1)
                    await message.nack(requeue=True)
                    return
                if attempt < RETRY_MAX:
                    await self._republish(f"{self.queue_name}.retry.{attempt + 1}", message,
                                          {"x-attempt": attempt + 1})
                    await self._hook(self.on_retry, envelope, attempt + 1, type(error).__name__)
                else:
                    await self._dead_letter(message, envelope, attempt, "TRANSIENT", "RETRY_EXHAUSTED")
            await message.ack()  # chỉ ack sau khi xử lý xong hoặc bản retry/DLQ đã được broker xác nhận
        except Exception as error:  # noqa: BLE001
            log.error("process_failed", queue=self.queue_name, error=type(error).__name__)
            await message.nack(requeue=True)
