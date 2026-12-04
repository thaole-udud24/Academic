"""Thao tác dùng chung trong test."""
from sqlalchemy import select

from academic_app import registration_service as svc
from academic_app.models import Outbox
from academic_app.outbox_relay import publish_batch
from finance_app.models import Receivable, ReceivableItem
from notification_app.models import Notification


async def register(w, student, courses, semester="2026-1"):
    async with w.academic_sf() as s, s.begin():
        return await svc.register(s, student, semester, courses)


async def cancel(w, student, courses, semester="2026-1"):
    async with w.academic_sf() as s, s.begin():
        return await svc.cancel(s, student, semester, courses)


async def relay(w):
    return await publish_batch(w.academic_sf, w.bus)


async def receivables(w, student="SV001", semester="2026-1"):
    async with w.finance_sf() as s:
        return (await s.execute(select(Receivable).where(Receivable.studentId == student,
                                                         Receivable.semester == semester))).scalars().all()


async def items(w, receivable_id):
    async with w.finance_sf() as s:
        return (await s.execute(select(ReceivableItem).where(
            ReceivableItem.receivableId == receivable_id))).scalars().all()


async def notifications(w, student="SV001"):
    async with w.notification_sf() as s:
        return (await s.execute(select(Notification).where(Notification.studentId == student))).scalars().all()


async def outbox(w):
    async with w.academic_sf() as s:
        return (await s.execute(select(Outbox).order_by(Outbox.timestamp))).scalars().all()


async def full_flow(w, student, courses, semester="2026-1"):
    result = await register(w, student, courses, semester)
    await relay(w)
    await w.bus.drain(include_retries=True)
    return result
