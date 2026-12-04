"""Consumer notification.receivable.in (IF-08): PR-09 xác định người nhận, dựng nội dung, gửi; PR-10 ghi kết quả và phát EV-04, EV-05."""
import re

from sqlalchemy import select

from common.amqp import BusinessError, TransientError, step_logged
from common.envelope import fmt_ts, make_envelope, now_utc, parse_ts
from notification_app import templates
from notification_app.models import Notification, ProcessedEvent, RecipientContact, Template

CONSUMER, SOURCE = "notification", "notification"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class NotificationHandler:
    def __init__(self, session_factory, publisher, sender, channel_name: str = "EMAIL_SANDBOX") -> None:
        self.sf, self.publisher, self.sender, self.channel_name = session_factory, publisher, sender, channel_name

    async def _step(self, envelope: dict, step: str, result: str = "OK", **kw) -> None:
        await step_logged(self.publisher, SOURCE, envelope["transactionId"], envelope["eventId"], envelope["type"],
                          step, result, **kw)

    async def _emit(self, envelope: dict, type_: str, notification: Notification, routing_key: str) -> None:
        payload = {"notificationId": notification.notificationId, "studentId": notification.studentId,
                   "semester": notification.semester, "status": notification.status,
                   "attemptCount": notification.attemptCount}
        if notification.status == "SENT":
            payload["sentAt"] = fmt_ts(notification.sentAt)
        else:
            payload["failureReason"] = notification.failureReason or "UNKNOWN"
        event = make_envelope(type_, envelope["transactionId"], payload, event_id=f"{envelope['eventId']}-N",
                              timestamp=now_utc())
        await self.publisher.publish("notification.events", routing_key, event)

    async def handle(self, envelope: dict) -> None:
        event_id, p = envelope["eventId"], envelope["payload"]
        async with self.sf() as session:
            done = await session.get(ProcessedEvent, (CONSUMER, event_id))          # BR-08
        if done is not None:
            await self._step(envelope, "SKIPPED", "SKIPPED")
            if not done.resultPublished:
                await self._finish(envelope, p, event_id)
            return
        async with self.sf() as session, session.begin():
            contact = (await session.execute(select(RecipientContact).where(
                RecipientContact.studentId == p["studentId"]))).scalar_one_or_none()
            template = (await session.execute(select(Template).where(
                Template.templateCode == p["templateCode"], Template.active.is_(True)))).scalar_one_or_none()
            notification = (await session.execute(select(Notification).where(
                Notification.sourceEventId == event_id).with_for_update())).scalar_one_or_none()
            if notification is None:
                notification = Notification(transactionId=envelope["transactionId"], sourceEventId=event_id,
                                            studentId=p["studentId"], semester=p["semester"],
                                            channel=self.channel_name, status="FAILED", attemptCount=0,
                                            createdAt=now_utc(), amountUpdatedAt=parse_ts(p["amountUpdatedAt"]))
                session.add(notification)
            if template is None:
                raise BusinessError("TEMPLATE_NOT_FOUND")
            notification.templateId = template.templateId
            if contact is None or not contact.email or not EMAIL_RE.match(contact.email):   # BR-13
                notification.status, notification.failureReason = "FAILED", "MISSING_CONTACT"
                await session.flush()
                failed = True
            else:
                notification.contactId = contact.contactId
                subject, body = templates.render(template.subject, template.body, semester=p["semester"],
                                                 amount=p["amountVnd"], due_date=p["dueDate"],
                                                 updated_at=p["amountUpdatedAt"])
                notification.content = body
                notification.attemptCount += 1
                to = contact.email
                failed = False
        if failed:
            await self._emit(envelope, "NotificationFailed", notification, "notification.failed")
            await self._step(envelope, "NOTIFICATION_FAILED", "ERROR", error_category="BUSINESS",
                             error_code="MISSING_CONTACT")
            raise BusinessError("MISSING_CONTACT")                                  # DLQ ngay, không retry
        try:
            await self.sender.send(to, subject, body)
        except TransientError:
            async with self.sf() as session, session.begin():
                row = (await session.execute(select(Notification).where(
                    Notification.sourceEventId == event_id))).scalar_one()
                row.status, row.failureReason = "FAILED", "SEND_ERROR"
                await session.flush()
            await self._emit(envelope, "NotificationFailed", row, "notification.failed")
            raise
        async with self.sf() as session, session.begin():
            row = (await session.execute(select(Notification).where(
                Notification.sourceEventId == event_id))).scalar_one()
            row.status, row.failureReason, row.sentAt = "SENT", None, now_utc()
            session.add(ProcessedEvent(consumerName=CONSUMER, eventId=event_id, transactionId=envelope["transactionId"],
                                       outcome="SENT", resultPublished=False, processedAt=now_utc()))
        await self._finish(envelope, p, event_id)

    async def _finish(self, envelope: dict, p: dict, event_id: str) -> None:
        """Phát NotificationSent sau khi đã lưu; chỉ đánh dấu resultPublished sau publisher confirm."""
        async with self.sf() as session, session.begin():
            row = (await session.execute(select(Notification).where(
                Notification.sourceEventId == event_id))).scalar_one()
            try:
                await self._emit(envelope, "NotificationSent", row, "notification.sent")
            except Exception as error:  # noqa: BLE001
                raise TransientError() from error
            done = await session.get(ProcessedEvent, (CONSUMER, event_id))
            done.resultPublished = True
        await self._step(envelope, "NOTIFICATION_SENT")

    async def on_retry(self, envelope, attempt: int, error: str) -> None:
        if envelope:
            await self._step(envelope, "RETRY", "ERROR", error_category="TRANSIENT", error_code=error, attempt=attempt)

    async def on_dlq(self, envelope, attempt: int, category: str, code: str) -> None:
        if envelope and "transactionId" in envelope:
            await self._step(envelope, "DLQ", "ERROR", error_category=category, error_code=code, attempt=attempt)
