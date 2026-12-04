"""Consumer finance.registration.in (IF-05): PR-05 kiểm tra trùng và cũ, PR-06 tính học phí, PR-07 phát ReceivableCreated."""
import os

from sqlalchemy import select

from common.amqp import BusinessError, TransientError, step_logged
from common.envelope import aware, fmt_ts, make_envelope, now_utc, parse_ts
from finance_app import repo, tuition
from finance_app.models import ProcessedEvent, Receivable, TuitionRate

CONSUMER = "finance"
SOURCE = "finance"


class FinanceHandler:
    def __init__(self, session_factory, publisher) -> None:
        self.sf, self.publisher = session_factory, publisher
        self.due_days = int(os.environ.get("DUE_DAYS", "15"))

    async def _step(self, envelope: dict, step: str, result: str = "OK", **kw) -> None:
        await step_logged(self.publisher, SOURCE, envelope["transactionId"], envelope["eventId"], envelope["type"],
                          step, result, **kw)

    async def handle(self, envelope: dict) -> None:
        event_id, payload = envelope["eventId"], envelope["payload"]
        event_ts = parse_ts(envelope["timestamp"])
        async with self.sf() as session, session.begin():
            processed = await repo.get_processed(session, CONSUMER, event_id)           # BR-08
            if processed is not None:
                needs_result, step = not processed.resultPublished, ("SKIPPED", "SKIPPED")
            else:
                needs_result, step = await self._apply(session, envelope, payload, event_ts)
        if step:
            await self._step(envelope, *step)
        if needs_result:
            await self._publish_result(envelope)

    async def _apply(self, session, envelope: dict, payload: dict, event_ts) -> tuple[bool, tuple | None]:
        """Trả về (cần phát ReceivableCreated, chặng cần ghi). Thay đổi và ProcessedEvent cùng một transaction."""
        event_id, now = envelope["eventId"], now_utc()
        receivable = await repo.get_receivable(session, payload["studentId"], payload["semester"])
        if receivable is not None and event_ts < aware(receivable.lastEventAt):         # BR-09
            session.add(ProcessedEvent(consumerName=CONSUMER, eventId=event_id, transactionId=envelope["transactionId"],
                                       outcome="SKIPPED_STALE", resultPublished=True, processedAt=now))
            return False, ("SKIPPED_STALE", "SKIPPED")
        if receivable is not None and event_ts == aware(receivable.lastEventAt):
            raise BusinessError("STALE_CONFLICT")                                       # BR-09: DLQ để kiểm tra
        rates = await repo.get_rates(session, payload["semester"])
        rate_ids = {r.courseType: r.tuitionRateId for r in (await session.execute(select(TuitionRate).where(
            TuitionRate.semester == payload["semester"]))).scalars().all()}
        state = await repo.load_state(session, receivable)
        try:
            result = tuition.apply_snapshot(state, payload["items"], rates, now, self.due_days)
        except tuition.MissingRate as error:
            raise BusinessError("MISSING_RATE") from error                              # BR-06: DLQ ngay
        if result.manual_review:                                                        # BR-07: chỉ đánh dấu
            receivable.needsManualReview, receivable.manualReviewReason = True, result.state.manualReviewReason
            outcome, step = "MANUAL_REVIEW", ("RECEIVABLE_APPLIED", "SKIPPED")
        else:
            await repo.save_state(session, receivable, payload["studentId"], payload["semester"], result.state,
                                  event_ts, now, rate_ids)
            outcome, step = result.changeType, ("RECEIVABLE_APPLIED", "OK")
        session.add(ProcessedEvent(consumerName=CONSUMER, eventId=event_id, transactionId=envelope["transactionId"],
                                   outcome=outcome, resultPublished=not result.should_notify, processedAt=now))
        return result.should_notify, step

    async def _publish_result(self, envelope: dict) -> None:
        """PR-07: nội dung lấy từ trạng thái hiện hành (BL-17); chỉ đánh dấu resultPublished sau publisher confirm."""
        payload = envelope["payload"]
        async with self.sf() as session, session.begin():
            processed = await repo.get_processed(session, CONSUMER, envelope["eventId"])
            receivable = await repo.get_receivable(session, payload["studentId"], payload["semester"])
            body = {"receivableId": receivable.receivableId, "studentId": receivable.studentId,
                    "semester": receivable.semester, "totalAmount": receivable.totalAmount,
                    "currency": receivable.currency, "status": receivable.status,
                    "dueDate": receivable.dueDate.isoformat(), "updatedAt": fmt_ts(receivable.lastEventAt),
                    "changeType": processed.outcome}
            result_event = make_envelope("ReceivableCreated", envelope["transactionId"], body,
                                         event_id=f"{envelope['eventId']}-R", timestamp=now_utc())
            try:
                await self.publisher.publish("finance.events", "receivable.created", result_event)
            except Exception as error:  # noqa: BLE001
                raise TransientError() from error                                      # không ack: retry rồi phát lại kết quả
            processed.resultPublished = True
        await self._step(result_event, "RESULT_PUBLISHED")

    async def on_retry(self, envelope, attempt: int, error: str) -> None:
        if envelope:
            await self._step(envelope, "RETRY", "ERROR", error_category="TRANSIENT", error_code=error, attempt=attempt)

    async def on_dlq(self, envelope, attempt: int, category: str, code: str) -> None:
        if envelope and "transactionId" in envelope:
            await self._step(envelope, "DLQ", "ERROR", error_category=category, error_code=code, attempt=attempt)
