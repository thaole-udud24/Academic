"""Truy cập dữ liệu Finance."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from finance_app import tuition
from finance_app.models import ProcessedEvent, Receivable, ReceivableItem, TuitionRate


async def get_processed(session: AsyncSession, consumer: str, event_id: str) -> ProcessedEvent | None:
    return await session.get(ProcessedEvent, (consumer, event_id))


async def get_receivable(session: AsyncSession, student_id: str, semester: str) -> Receivable | None:
    return (await session.execute(select(Receivable).where(
        Receivable.studentId == student_id, Receivable.semester == semester).with_for_update())).scalar_one_or_none()


async def get_rates(session: AsyncSession, semester: str) -> dict[str, int]:
    rows = (await session.execute(select(TuitionRate).where(
        TuitionRate.semester == semester, TuitionRate.active.is_(True)))).scalars().all()
    return {row.courseType: row.unitPrice for row in rows}


async def load_state(session: AsyncSession, receivable: Receivable | None) -> tuition.State | None:
    if receivable is None:
        return None
    items = (await session.execute(select(ReceivableItem).where(
        ReceivableItem.receivableId == receivable.receivableId))).scalars().all()
    lines = [tuition.Line(i.courseId, i.credits, i.courseType, i.unitPrice, i.amount) for i in items]
    return tuition.State(receivable.status, receivable.totalAmount, receivable.dueDate, lines,
                         receivable.needsManualReview, receivable.manualReviewReason)


async def save_state(session: AsyncSession, receivable: Receivable | None, student_id: str, semester: str,
                     result: tuition.State, event_ts, now, rates_semester_ids: dict[str, str]) -> Receivable:
    if receivable is None:
        receivable = Receivable(studentId=student_id, semester=semester, currency="VND", createdAt=now,
                                totalAmount=0, status=result.status, dueDate=result.dueDate,
                                lastEventAt=event_ts, updatedAt=now)
        session.add(receivable)
        await session.flush()
    receivable.status, receivable.totalAmount, receivable.dueDate = result.status, result.totalAmount, result.dueDate
    receivable.needsManualReview, receivable.manualReviewReason = result.needsManualReview, result.manualReviewReason
    receivable.lastEventAt, receivable.updatedAt = event_ts, now
    existing = {i.courseId: i for i in (await session.execute(select(ReceivableItem).where(
        ReceivableItem.receivableId == receivable.receivableId))).scalars().all()}
    wanted = {line.courseId: line for line in result.lines}
    for course_id, item in existing.items():
        if course_id not in wanted:
            await session.delete(item)
    for course_id, line in wanted.items():
        item = existing.get(course_id)
        if item is None:
            session.add(ReceivableItem(receivableId=receivable.receivableId, courseId=course_id, credits=line.credits,
                                       courseType=line.courseType, unitPrice=line.unitPrice, amount=line.amount,
                                       tuitionRateId=rates_semester_ids.get(line.courseType)))
        else:
            item.credits, item.courseType, item.unitPrice, item.amount = (line.credits, line.courseType,
                                                                          line.unitPrice, line.amount)
    return receivable
