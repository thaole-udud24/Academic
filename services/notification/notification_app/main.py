"""Notification System: consumer gửi thông báo, API nạp liên hệ theo lô (IF-08, IF-09, IF-14, IF-16)."""
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from common.amqp import Consumer, Publisher, connect
from common.db import create_tables, make_engine, make_session_factory
from common.envelope import now_utc
from common.lifecycle import stop_all
from common.logging import configure, get_logger
from common.security import Principal, require
from notification_app.consumer import NotificationHandler
from notification_app.models import Base, Notification, RecipientContact, Template
from notification_app.sender import SmtpSender
from notification_app.templates import TEMPLATES

log = get_logger("notification")
state: dict = {}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure()
    engine = make_engine()
    await create_tables(engine, Base)
    sf = make_session_factory(engine)
    async with sf() as session, session.begin():
        have = set((await session.execute(select(Template.templateCode))).scalars().all())
        for code, (subject, body) in TEMPLATES.items():
            if code not in have:
                session.add(Template(templateCode=code, subject=subject, body=body, active=True))
    publisher = Publisher()
    await publisher.start()
    handler = NotificationHandler(sf, publisher, SmtpSender(), os.environ.get("NOTIFY_CHANNEL", "EMAIL_SANDBOX"))
    connection = await connect()
    channel = await connection.channel()
    consumer = Consumer(channel, "notification.receivable.in", handler.handle, on_retry=handler.on_retry,
                        on_dlq=handler.on_dlq)
    await consumer.start()
    state["session_factory"] = sf
    log.info("notification_started")
    yield
    await stop_all([consumer], publisher)
    await connection.close()
    await engine.dispose()


app = FastAPI(title="Notification System", version="1.0", lifespan=lifespan)


class ContactIn(BaseModel):
    studentId: str
    fullName: str | None = None
    email: str | None = None
    phone: str | None = None


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/contacts/bulk", status_code=201)
async def load_contacts(body: list[ContactIn], _p=Depends(require("ACADEMIC_STAFF"))) -> dict:
    """IF-14: nạp liên hệ theo lô, ghi đè theo studentId (BL-12). Họ tên, email, số điện thoại không ghi log."""
    async with state["session_factory"]() as session, session.begin():
        for item in body:
            row = (await session.execute(select(RecipientContact).where(
                RecipientContact.studentId == item.studentId))).scalar_one_or_none()
            if row is None:
                row = RecipientContact(studentId=item.studentId)
                session.add(row)
            row.fullName, row.email, row.phone, row.updatedAt = item.fullName, item.email, item.phone, now_utc()
    return {"count": len(body)}


@app.get("/notifications")
async def list_notifications(studentId: str | None = None,
                             principal: Principal = Depends(require("INTEGRATION_ADMIN", "STUDENT"))) -> list[dict]:
    if principal.role == "STUDENT":
        if not studentId or principal.sub != studentId:
            raise HTTPException(403, "FORBIDDEN")
    query = select(Notification)
    if studentId:
        query = query.where(Notification.studentId == studentId)
    query = query.order_by(Notification.createdAt.desc()).limit(100)
    async with state["session_factory"]() as session:
        rows = (await session.execute(query)).scalars().all()
    return [{"notificationId": r.notificationId, "studentId": r.studentId, "transactionId": r.transactionId,
             "semester": r.semester, "channel": r.channel, "status": r.status,
             "failureReason": r.failureReason, "attemptCount": r.attemptCount,
             "createdAt": r.createdAt.isoformat() if r.createdAt else None} for r in rows]
