import os

import pytest

os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("API_KEY_SERVICE", "test-service-key")

from tests.harness import Bus, FakeChannel, make_sf  # noqa: E402
from common.amqp import Consumer  # noqa: E402
from academic_app.models import Base as AcademicBase  # noqa: E402
from academic_app.models import Course, CoursePrerequisite, CompletedCourse, Student  # noqa: E402
from finance_app.models import Base as FinanceBase, TuitionRate  # noqa: E402
from notification_app.models import Base as NotificationBase, RecipientContact, Template  # noqa: E402
from notification_app.templates import TEMPLATES  # noqa: E402
from integration_app.models import Base as IntegrationBase  # noqa: E402
from integration_app.consumers import Handlers  # noqa: E402
from finance_app.consumer import FinanceHandler  # noqa: E402
from notification_app.consumer import NotificationHandler  # noqa: E402
from common.envelope import now_utc  # noqa: E402


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []
        self.fail_times = 0

    async def send(self, to: str, subject: str, body: str) -> None:
        from common.amqp import TransientError
        if self.fail_times > 0:
            self.fail_times -= 1
            raise TransientError()
        self.sent.append((to, subject, body))


class World:
    """Bốn hệ thống, mỗi hệ thống một CSDL riêng (DR-01), nối với nhau qua Bus."""


@pytest.fixture
async def world():
    w = World()
    w.bus = Bus()
    engines = []
    for name, base in (("academic", AcademicBase), ("finance", FinanceBase), ("notification", NotificationBase),
                       ("integration", IntegrationBase)):
        engine, sf = await make_sf()
        async with engine.begin() as connection:
            await connection.run_sync(base.metadata.create_all)
        setattr(w, f"{name}_sf", sf)
        engines.append(engine)
    w.sender = FakeSender()
    w.il = Handlers(w.integration_sf, w.bus)
    w.finance = FinanceHandler(w.finance_sf, w.bus)
    w.notification = NotificationHandler(w.notification_sf, w.bus, w.sender)
    channel = FakeChannel(w.bus)
    w.bus.consumers = {
        "il.registration.in": Consumer(channel, "il.registration.in", w.il.registration, on_retry=w.il.on_retry, on_dlq=w.il.on_dlq),
        "finance.registration.in": Consumer(channel, "finance.registration.in", w.finance.handle,
                                            on_retry=w.finance.on_retry, on_dlq=w.finance.on_dlq),
        "il.receivable.in": Consumer(channel, "il.receivable.in", w.il.receivable, on_retry=w.il.on_retry, on_dlq=w.il.on_dlq),
        "notification.receivable.in": Consumer(channel, "notification.receivable.in", w.notification.handle,
                                               on_retry=w.notification.on_retry, on_dlq=w.notification.on_dlq),
        "il.notification.result.in": Consumer(channel, "il.notification.result.in", w.il.notification_result,
                                              on_retry=w.il.on_retry, on_dlq=w.il.on_dlq),
        "il.log.in": Consumer(channel, "il.log.in", w.il.step_logged, retry=False),
    }
    async with w.academic_sf() as s, s.begin():
        s.add_all([
            Student(studentId="SV001", fullName="Sinh viên 001", email="sv001@sandbox.local", phone="0900000001"),
            Student(studentId="SV002", fullName="Sinh viên 002", email="sv002@sandbox.local", phone="0900000002"),
            Student(studentId="SV003", fullName="Sinh viên 003", email="sv003@sandbox.local", phone="0900000003"),
            Student(studentId="SV004", fullName="Sinh viên 004", email="sv004@sandbox.local", phone="0900000004"),
            Course(courseId="IT101", courseName="A", credits=3, courseType="THEORY", capacity=100, scheduleSlot="T2-S1"),
            Course(courseId="IT102", courseName="B", credits=2, courseType="PRACTICE", capacity=100, scheduleSlot="T3-S1"),
            Course(courseId="IT103", courseName="C", credits=3, courseType="THEORY", capacity=100, scheduleSlot="T4-S1"),
            Course(courseId="IT201", courseName="D", credits=3, courseType="THEORY", capacity=100, scheduleSlot="T5-S1"),
            Course(courseId="IT104", courseName="E", credits=2, courseType="THEORY", capacity=100, scheduleSlot="T2-S1"),
            Course(courseId="IT301", courseName="F", credits=3, courseType="THEORY", capacity=2, scheduleSlot="T6-S1"),
        ])
        await s.flush()
        s.add_all([CoursePrerequisite(courseId="IT201", prerequisiteCourseId="IT101"),
                   CompletedCourse(studentId="SV002", courseId="IT101")])
    async with w.finance_sf() as s, s.begin():
        s.add_all([TuitionRate(semester="2026-1", courseType="THEORY", unitPrice=500000, active=True),
                   TuitionRate(semester="2026-1", courseType="PRACTICE", unitPrice=650000, active=True)])
    async with w.notification_sf() as s, s.begin():
        for code, (subject, body) in TEMPLATES.items():
            s.add(Template(templateCode=code, subject=subject, body=body, active=True))
        for n in range(1, 5):
            s.add(RecipientContact(studentId=f"SV00{n}", fullName=f"Sinh viên 00{n}", email=f"sv00{n}@sandbox.local",
                                   phone=f"090000000{n}", updatedAt=now_utc()))
    yield w
    for engine in engines:
        await engine.dispose()
