"""Ghi và đọc TransactionLog; trạng thái tổng hợp và cảnh báo (FR-05, MR-03, MR-04)."""
from datetime import timedelta

from sqlalchemy import func, select

from common.envelope import aware, now_utc, parse_ts
from integration_app.models import TransactionLog


async def write(session_factory, *, transaction_id: str, event_id: str, type_: str, source: str, step: str,
                result: str = "OK", error_category: str | None = None, error_code: str | None = None,
                message: str | None = None, attempt: int = 0, logged_at=None) -> None:
    async with session_factory() as session, session.begin():
        session.add(TransactionLog(transactionId=transaction_id or "N/A", eventId=event_id or "N/A", type=type_ or "N/A",
                                   sourceSystem=source, step=step, result=result, errorCategory=error_category,
                                   errorCode=error_code, message=message, attemptCount=attempt,
                                   loggedAt=logged_at or now_utc()))


async def write_step_logged(session_factory, envelope: dict) -> None:
    p = envelope["payload"]
    await write(session_factory, transaction_id=envelope["transactionId"], event_id=p["sourceEventId"],
                type_=p.get("sourceType", envelope["type"]), source=p["sourceSystem"], step=p["step"],
                result=p["result"], error_category=p.get("errorCategory"), error_code=p.get("errorCode"),
                attempt=p.get("attemptCount", 0), logged_at=parse_ts(p["loggedAt"]))


def overall_status(steps: list[str], manual: bool = False) -> str:
    """Trạng thái tổng hợp từ các chặng của một giao dịch (Bước 7, mục 7.4)."""
    s = set(steps)
    if "NOTIFICATION_SENT" in s:
        return "NOTIFIED"
    if ("DLQ" in s or "REJECTED" in s) and "REPLAYED" not in s:
        return "IN_DLQ"
    if manual:
        return "MANUAL_REVIEW"
    if "NOTIFICATION_FAILED" in s:
        return "NOTIFICATION_FAILED"
    if "RECEIVABLE_APPLIED" in s:
        return "APPLIED"
    return "ACCEPTED" if "OUTBOX_WRITTEN" in s else "UNKNOWN"


async def transaction_view(session_factory, transaction_id: str) -> dict | None:
    async with session_factory() as session:
        rows = (await session.execute(select(TransactionLog).where(
            TransactionLog.transactionId == transaction_id).order_by(TransactionLog.loggedAt))).scalars().all()
    if not rows:
        return None
    manual = any(r.step == "RECEIVABLE_APPLIED" and r.result == "SKIPPED" for r in rows)
    steps = [{"loggedAt": aware(r.loggedAt).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
              "sourceSystem": r.sourceSystem, "step": r.step, "result": r.result, "eventId": r.eventId,
              "errorCode": r.errorCode, "attemptCount": r.attemptCount} for r in rows]
    return {"transactionId": transaction_id, "status": overall_status([r.step for r in rows], manual), "steps": steps}


async def list_transactions(session_factory, limit: int = 50) -> list[dict]:
    async with session_factory() as session:
        rows = (await session.execute(select(TransactionLog).order_by(TransactionLog.loggedAt.desc()).limit(limit * 10))).scalars().all()
    grouped: dict[str, list[TransactionLog]] = {}
    for r in rows:
        grouped.setdefault(r.transactionId, []).append(r)
    out = []
    for tx_id, tx_rows in list(grouped.items())[:limit]:
        ordered = sorted(tx_rows, key=lambda x: x.loggedAt)
        manual = any(r.step == "RECEIVABLE_APPLIED" and r.result == "SKIPPED" for r in ordered)
        last = ordered[-1]
        out.append({
            "transactionId": tx_id,
            "type": ordered[0].type,
            "status": overall_status([r.step for r in ordered], manual),
            "stepCount": len(ordered),
            "lastStep": last.step,
            "lastResult": last.result,
            "updatedAt": aware(last.loggedAt).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        })
    return out


async def alerts(session_factory, threshold: int, window_s: int, display_s: int) -> dict:
    now = now_utc()
    async with session_factory() as session:
        failures = (await session.execute(select(func.count()).select_from(TransactionLog).where(
            TransactionLog.result == "ERROR", TransactionLog.loggedAt >= now - timedelta(seconds=window_s)))).scalar_one()
        recent_dlq = (await session.execute(select(func.count()).select_from(TransactionLog).where(
            TransactionLog.step.in_(["DLQ", "REJECTED"]),
            TransactionLog.loggedAt >= now - timedelta(seconds=display_s)))).scalar_one()
    active = []
    if failures >= threshold:
        active.append({"code": "FAILURE_THRESHOLD", "count": failures, "windowSeconds": window_s})
    if recent_dlq:
        active.append({"code": "NEW_DLQ_MESSAGE", "count": recent_dlq, "displaySeconds": display_s})
    return {"alerts": active}
