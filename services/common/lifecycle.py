"""Khởi động và dừng êm: consumer ngừng nhận message mới, hoàn tất message đang xử lý (CFG-14)."""
import os

GRACE_S = float(os.environ.get("SHUTDOWN_GRACE_S", "30"))


async def stop_all(consumers, publisher) -> None:
    for consumer in consumers:
        await consumer.stop(GRACE_S)
    if publisher is not None:
        await publisher.close()
