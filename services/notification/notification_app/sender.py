"""Kênh gửi EMAIL_SANDBOX qua SMTP tới Mailpit (IF-16, CFG-06)."""
import asyncio
import os
import smtplib
from email.message import EmailMessage

from common.amqp import TransientError


class SmtpSender:
    def __init__(self) -> None:
        self.host = os.environ.get("SMTP_HOST", "mailpit")
        self.port = int(os.environ.get("SMTP_PORT", "1025"))
        self.timeout = float(os.environ.get("HTTP_TIMEOUT_S", "3"))

    def _send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = "hocphi@truong.sandbox", to, subject
        message.set_content(body)
        with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
            smtp.send_message(message)

    async def send(self, to: str, subject: str, body: str) -> None:
        try:
            await asyncio.to_thread(self._send, to, subject, body)
        except (OSError, smtplib.SMTPException) as error:  # lỗi kênh là lỗi tạm thời
            raise TransientError() from error
