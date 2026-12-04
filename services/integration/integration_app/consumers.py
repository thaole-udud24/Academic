"""Các consumer của Integration Layer: PR-03/PR-04 (đăng ký), PR-08 (khoản thu), PR-11 (kết quả và nhật ký)."""
from common.amqp import BusinessError
from integration_app import logstore, transformer, validator

SOURCE = "integration"


class Handlers:
    def __init__(self, session_factory, publisher) -> None:
        self.sf, self.publisher = session_factory, publisher

    async def _log(self, envelope: dict, step: str, result: str = "OK", **kw) -> None:
        await logstore.write(self.sf, transaction_id=envelope.get("transactionId", "N/A"),
                             event_id=envelope.get("eventId", "N/A"), type_=envelope.get("type", "N/A"),
                             source=SOURCE, step=step, result=result, **kw)

    async def _validate(self, envelope) -> None:
        try:
            validator.validate_event(envelope)
        except validator.SchemaError as error:
            data = envelope if isinstance(envelope, dict) else {}
            await self._log(data, "REJECTED", "ERROR", error_category="BUSINESS", error_code=error.code,
                            message=error.detail[:200])  # chỉ vị trí và ràng buộc, không có giá trị (SR-03)
            raise BusinessError(error.code) from error
        await self._log(envelope, "VALIDATED")

    async def registration(self, envelope: dict) -> None:
        """il.registration.in: kiểm tra, TF-01/TF-02, chuyển tiếp tới Finance (IF-03, IF-04)."""
        await self._validate(envelope)
        out = transformer.registration_to_finance(envelope)
        await self._log(envelope, "TRANSFORMED")
        await self.publisher.publish("integration.out", "finance.registration", out)
        await self._log(envelope, "FORWARDED")

    async def receivable(self, envelope: dict) -> None:
        """il.receivable.in: kiểm tra, TF-03, chuyển tiếp tới Notification (IF-07)."""
        await self._validate(envelope)
        out = transformer.receivable_to_notification(envelope)
        await self._log(envelope, "TRANSFORMED")
        await self.publisher.publish("integration.out", "notification.receivable", out)
        await self._log(envelope, "FORWARDED")

    async def notification_result(self, envelope: dict) -> None:
        """il.notification.result.in: ghi NOTIFICATION_SENT hoặc NOTIFICATION_FAILED (EV-04, EV-05)."""
        await self._validate(envelope)
        failed = envelope["type"] == "NotificationFailed"
        await self._log(envelope, "NOTIFICATION_FAILED" if failed else "NOTIFICATION_SENT",
                        "ERROR" if failed else "OK", error_code=envelope["payload"].get("failureReason"),
                        attempt=envelope["payload"].get("attemptCount", 0))

    async def step_logged(self, envelope: dict) -> None:
        """il.log.in: StepLogged từ Academic, Finance, Notification (EV-06)."""
        validator.validate_event(envelope)
        await logstore.write_step_logged(self.sf, envelope)

    async def on_retry(self, envelope, attempt: int, error: str) -> None:
        if envelope:
            await self._log(envelope, "RETRY", "ERROR", error_category="TRANSIENT", error_code=error, attempt=attempt)

    async def on_dlq(self, envelope, attempt: int, category: str, code: str) -> None:
        await self._log(envelope or {}, "DLQ", "ERROR", error_category=category, error_code=code, attempt=attempt)
