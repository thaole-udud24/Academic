"""Đăng ký và hủy học phần (PR-01): kiểm tra BR-10, giữ chỗ nguyên tử, ghi Outbox cùng transaction (FR-01, FR-02, FR-06)."""
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from common.envelope import aware, make_envelope, new_transaction_id, now_utc
from academic_app.models import (CompletedCourse, Course, CoursePrerequisite, Outbox, Registration,
                                 RegistrationItem, Student)


class RejectedError(Exception):
    """Yêu cầu bị từ chối trọn gói; không phải lỗi tích hợp, không có sự kiện."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__(";".join(reasons))
        self.reasons = reasons


async def _registration(session: AsyncSession, student_id: str, semester: str) -> Registration | None:
    return (await session.execute(select(Registration).where(
        Registration.studentId == student_id, Registration.semester == semester).with_for_update())).scalar_one_or_none()


async def _items(session: AsyncSession, registration_id: str) -> dict[str, RegistrationItem]:
    rows = (await session.execute(select(RegistrationItem).where(
        RegistrationItem.registrationId == registration_id))).scalars().all()
    return {row.courseId: row for row in rows}


def _snapshot(items: dict[str, RegistrationItem]) -> list[dict]:
    return [{"courseId": i.courseId, "credits": i.credits, "type": i.courseType}
            for i in sorted(items.values(), key=lambda x: x.courseId) if i.status == "CONFIRMED"]


def _next_timestamp(registration: Registration | None, now):
    """BL-16: timestamp tăng dần theo studentId + semester."""
    if registration is not None and registration.updatedAt is not None and now <= aware(registration.updatedAt):
        return aware(registration.updatedAt) + timedelta(milliseconds=1)
    return now


def _outbox(session: AsyncSession, type_: str, transaction_id: str, student_id: str, semester: str,
            courses: list[dict], timestamp) -> Outbox:
    envelope = make_envelope(type_, transaction_id,
                             {"studentId": student_id, "semester": semester, "courses": courses}, timestamp=timestamp)
    row = Outbox(eventId=envelope["eventId"], transactionId=transaction_id, type=type_, version="1.0",
                 timestamp=timestamp, payload=envelope["payload"], publishStatus="PENDING", attemptCount=0)
    session.add(row)
    return row


async def register(session: AsyncSession, student_id: str, semester: str, course_ids: list[str]) -> dict:
    """Gọi trong `session.begin()`; ném RejectedError thì transaction được rollback, không có Outbox."""
    now = now_utc()
    course_ids = sorted(set(course_ids))
    if await session.get(Student, student_id) is None:
        raise RejectedError(["STUDENT_NOT_FOUND"])
    courses = {c.courseId: c for c in (await session.execute(
        select(Course).where(Course.courseId.in_(course_ids)))).scalars().all()}
    errors = [f"COURSE_NOT_FOUND:{cid}" for cid in course_ids if cid not in courses]
    registration = await _registration(session, student_id, semester)
    items = await _items(session, registration.registrationId) if registration else {}
    confirmed_slots = {cid: (await session.get(Course, cid)).scheduleSlot
                       for cid, item in items.items() if item.status == "CONFIRMED"}
    completed = set((await session.execute(select(CompletedCourse.courseId).where(
        CompletedCourse.studentId == student_id))).scalars().all())
    slots = dict(confirmed_slots)
    for cid, course in courses.items():
        if cid in items and items[cid].status == "CONFIRMED":
            errors.append(f"ALREADY_REGISTERED:{cid}")
            continue
        needed = (await session.execute(select(CoursePrerequisite.prerequisiteCourseId).where(
            CoursePrerequisite.courseId == cid))).scalars().all()
        errors += [f"PREREQUISITE_NOT_MET:{cid}:{p}" for p in needed if p not in completed]
        clash = [other for other, slot in slots.items() if slot == course.scheduleSlot]
        errors += [f"SCHEDULE_CONFLICT:{cid}:{other}" for other in clash]
        slots[cid] = course.scheduleSlot
    if not errors:  # giữ chỗ nguyên tử: chỉ tăng khi còn chỗ (NFR-02)
        for cid in courses:
            result = await session.execute(update(Course).where(
                Course.courseId == cid, Course.seatsTaken < Course.capacity).values(seatsTaken=Course.seatsTaken + 1))
            if result.rowcount == 0:
                errors.append(f"CAPACITY_FULL:{cid}")
    if errors:
        raise RejectedError(errors)
    timestamp = _next_timestamp(registration, now)
    if registration is None:
        registration = Registration(studentId=student_id, semester=semester, status="CONFIRMED",
                                    createdAt=timestamp, updatedAt=timestamp)
        session.add(registration)
        await session.flush()
    registration.status, registration.updatedAt = "CONFIRMED", timestamp
    for cid, course in courses.items():
        item = items.get(cid)
        if item is None:
            item = RegistrationItem(registrationId=registration.registrationId, courseId=cid,
                                    credits=course.credits, courseType=course.courseType, status="CONFIRMED",
                                    registeredAt=timestamp)
            session.add(item)
            items[cid] = item
        else:  # đăng ký lại sau khi hủy dùng lại cùng bản ghi
            item.status, item.registeredAt, item.cancelledAt = "CONFIRMED", timestamp, None
            item.credits, item.courseType = course.credits, course.courseType
    transaction_id = new_transaction_id(now)
    snapshot = _snapshot(items)
    _outbox(session, "RegistrationConfirmed", transaction_id, student_id, semester, snapshot, timestamp)
    return {"transactionId": transaction_id, "status": "CONFIRMED", "registrationId": registration.registrationId,
            "courses": snapshot}


async def cancel(session: AsyncSession, student_id: str, semester: str, course_ids: list[str]) -> dict:
    now = now_utc()
    course_ids = sorted(set(course_ids))
    registration = await _registration(session, student_id, semester)
    items = await _items(session, registration.registrationId) if registration else {}
    errors = [f"NOT_CONFIRMED:{cid}" for cid in course_ids
              if cid not in items or items[cid].status != "CONFIRMED"]
    if errors or not course_ids:
        raise RejectedError(errors or ["EMPTY_REQUEST"])
    timestamp = _next_timestamp(registration, now)
    for cid in course_ids:
        items[cid].status, items[cid].cancelledAt = "CANCELLED", timestamp
        await session.execute(update(Course).where(Course.courseId == cid, Course.seatsTaken > 0)
                              .values(seatsTaken=Course.seatsTaken - 1))
    snapshot = _snapshot(items)
    registration.status = "CONFIRMED" if snapshot else "CANCELLED"
    registration.updatedAt = timestamp
    transaction_id = new_transaction_id(now)
    _outbox(session, "RegistrationCancelled", transaction_id, student_id, semester, snapshot, timestamp)
    return {"transactionId": transaction_id, "status": registration.status, "courses": snapshot}
