"""Outbox relay (PR-02): phát bản ghi PENDING lên broker, đánh dấu PUBLISHED sau khi broker xác nhận."""
import asyncio
import os
import signal

from sqlalchemy import select

from common.amqp import Publisher, step_logged
from common.db import make_engine, make_session_factory
from common.envelope import fmt_ts, now_utc
from common.logging import configure, get_logger
from academic_app.models import Outbox

log = get_logger("relay")
POLL_S = int(os.environ.get("OUTBOX_POLL_MS", "200")) / 1000
BATCH = int(os.environ.get("OUTBOX_BATCH", "100"))
ROUTING_KEY = {"RegistrationConfirmed": "registration.confirmed", "RegistrationCancelled": "registration.cancelled"}


async def publish_batch(session_factory, publisher, batch: int = BATCH) -> int:
    async with session_factory() as session, session.begin():
        rows = (await session.execute(select(Outbox).where(Outbox.publishStatus == "PENDING")
                                      .order_by(Outbox.timestamp).limit(batch)
                                      .with_for_update(skip_locked=True))).scalars().all()
        for row in rows:
            envelope = {"eventId": row.eventId, "transactionId": row.transactionId, "type": row.type,
                        "version": row.version, "timestamp": fmt_ts(row.timestamp), "payload": row.payload}
            try:
                await publisher.publish("academic.events", ROUTING_KEY[row.type], envelope)
            except Exception as error:  # noqa: BLE001  giữ PENDING, chu kỳ sau thử lại
                row.attemptCount += 1
                log.warning("publish_failed", eventId=row.eventId, error=type(error).__name__)
                continue
            row.publishStatus, row.publishedAt = "PUBLISHED", now_utc()
            await step_logged(publisher, "academic", row.transactionId, row.eventId, row.type, "OUTBOX_WRITTEN")
            await step_logged(publisher, "academic", row.transactionId, row.eventId, row.type, "PUBLISHED")
        return len(rows)


async def main() -> None:
    configure()
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)  # dừng êm
    session_factory = make_session_factory(make_engine())
    publisher = Publisher()
    await publisher.start()
    log.info("relay_started")
    while not stop.is_set():
        try:
            sent = await publish_batch(session_factory, publisher)
        except Exception as error:  # noqa: BLE001
            log.error("relay_error", error=type(error).__name__)
            sent = 0
        if sent == 0:
            await asyncio.sleep(POLL_S)
    await publisher.close()


if __name__ == "__main__":
    asyncio.run(main())
