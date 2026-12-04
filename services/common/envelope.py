"""Envelope chuẩn của mọi sự kiện: eventId, transactionId, type, version, timestamp, payload (IR-02, IR-04)."""
import uuid
from datetime import datetime, timezone


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime) -> datetime:
    """Chuẩn hóa về UTC có múi giờ (SQLite trả datetime không múi giờ)."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def fmt_ts(value: datetime) -> str:
    return aware(value).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_ts(value: str) -> datetime:
    return aware(datetime.fromisoformat(value.replace("Z", "+00:00")))


def new_transaction_id(now: datetime | None = None) -> str:
    return f"trx-{(now or now_utc()):%Y%m%d}-{uuid.uuid4().hex[:6]}"


def new_event_id() -> str:
    return f"evt-{uuid.uuid4().hex[:8]}"


def make_envelope(type_: str, transaction_id: str, payload: dict, *, event_id: str | None = None,
                  timestamp: datetime | None = None, version: str = "1.0") -> dict:
    return {
        "eventId": event_id or new_event_id(),
        "transactionId": transaction_id,
        "type": type_,
        "version": version,
        "timestamp": fmt_ts(timestamp or now_utc()),
        "payload": payload,
    }
