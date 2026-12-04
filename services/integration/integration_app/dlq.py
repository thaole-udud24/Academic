"""Xem và phát lại message trong DLQ (IF-15, FR-08). Phát lại giữ nguyên eventId, transactionId."""
import json

from aio_pika import DeliveryMode, Message

DLQ_QUEUES = ["il.registration.in.dlq", "finance.registration.in.dlq", "il.receivable.in.dlq",
              "notification.receivable.in.dlq", "il.notification.result.in.dlq"]


async def summary(channel) -> list[dict]:
    result = []
    for name in DLQ_QUEUES:
        queue = await channel.declare_queue(name, passive=True)
        result.append({"queue": name, "messages": queue.declaration_result.message_count})
    return result


async def peek(channel, queue_name: str, limit: int = 20) -> list[dict]:
    queue = await channel.get_queue(queue_name, ensure=False)
    fetched, out = [], []
    for _ in range(limit):
        message = await queue.get(fail=False, no_ack=False)
        if message is None:
            break
        fetched.append(message)
        headers = message.headers or {}
        envelope = json.loads(message.body)
        out.append({"eventId": envelope.get("eventId"), "transactionId": envelope.get("transactionId"),
                    "type": envelope.get("type"), "errorCategory": headers.get("x-error-category"),
                    "errorCode": headers.get("x-error-code"), "attempt": headers.get("x-attempt")})
    for message in fetched:
        await message.nack(requeue=True)  # xem không làm mất message
    return out


async def replay(channel, queue_name: str, count: int, on_replayed) -> int:
    """Phát lại tối đa `count` message về queue gốc (tên queue bỏ hậu tố .dlq)."""
    if queue_name not in DLQ_QUEUES:
        raise ValueError("UNKNOWN_DLQ")
    origin = queue_name[: -len(".dlq")]
    queue = await channel.get_queue(queue_name, ensure=False)
    replayed = 0
    for _ in range(count):
        message = await queue.get(fail=False, no_ack=False)
        if message is None:
            break
        headers = {k: v for k, v in (message.headers or {}).items() if not k.startswith("x-error")}
        headers["x-attempt"] = 0
        out = Message(body=message.body, delivery_mode=DeliveryMode.PERSISTENT, content_type="application/json",
                      headers=headers)
        await channel.default_exchange.publish(out, routing_key=origin)
        await message.ack()
        await on_replayed(json.loads(message.body))
        replayed += 1
    return replayed
