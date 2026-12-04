"""TC-06 Finance không phản hồi; TC-07 thiếu đơn giá; TC-08 lỗi Notification; TC-09 sai hợp đồng dữ liệu."""
import json

from sqlalchemy import select

from common import amqp
from finance_app.models import TuitionRate
from integration_app import logstore
from notification_app.models import RecipientContact
from tests import helpers as h
from tests.harness import FakeMessage, FlakyOnce


async def test_TC06a_Finance_ngừng_rồi_chạy_lại_không_mất_sự_kiện(world):
    world.bus.down.add("finance.registration.in")
    result = await h.register(world, "SV001", ["IT101", "IT102"])
    assert result["status"] == "CONFIRMED"  # IR-01: đăng ký vẫn thành công
    await h.relay(world)
    await world.bus.drain(include_retries=True)
    assert await h.receivables(world) == [] and len(world.bus.queues["finance.registration.in"]) == 1
    world.bus.down.discard("finance.registration.in")
    await world.bus.drain(include_retries=True)
    (receivable,) = await h.receivables(world)
    assert receivable.totalAmount == 2_800_000


async def test_TC06b_hết_lượt_retry_vào_DLQ_có_cảnh_báo_rồi_phát_lại(world):
    world.bus.consumers["finance.registration.in"].handler = FlakyOnce(world.finance.handle, 99)
    result = await h.register(world, "SV001", ["IT101", "IT102"])
    await h.relay(world)
    await world.bus.drain(include_retries=True)
    assert len(world.bus.dlq["finance.registration.in"]) == 1
    message = world.bus.dlq["finance.registration.in"][0]
    assert message.headers["x-error-category"] == "TRANSIENT" and message.headers["x-error-code"] == "RETRY_EXHAUSTED"
    assert message.headers["x-attempt"] == amqp.RETRY_MAX == 3  # MR-01: đúng 3 lần thử lại
    view = await logstore.transaction_view(world.integration_sf, result["transactionId"])
    steps = [s["step"] for s in view["steps"]]
    assert steps.count("RETRY") == 3 and "DLQ" in steps and view["status"] == "IN_DLQ"
    alert = await logstore.alerts(world.integration_sf, threshold=5, window_s=300, display_s=60)
    assert any(a["code"] == "NEW_DLQ_MESSAGE" for a in alert["alerts"])  # MR-04
    world.bus.consumers["finance.registration.in"].handler = world.finance.handle  # Finance phục hồi
    assert world.bus.replay_dlq("finance.registration.in") == 1
    await world.bus.drain(include_retries=True)
    (receivable,) = await h.receivables(world)
    assert receivable.totalAmount == 2_800_000


async def test_TC06_lỗi_tạm_thời_phục_hồi_trong_thời_gian_retry(world):
    world.bus.consumers["finance.registration.in"].handler = FlakyOnce(world.finance.handle, 2)
    await h.full_flow(world, "SV001", ["IT101", "IT102"])
    assert len(await h.receivables(world)) == 1 and not world.bus.dlq["finance.registration.in"]


async def test_TC07_thiếu_đơn_giá_DLQ_ngay_không_retry_không_thông_báo_rồi_phát_lại(world):
    async with world.finance_sf() as s, s.begin():
        rate = (await s.execute(select(TuitionRate).where(TuitionRate.courseType == "PRACTICE"))).scalar_one()
        rate.active = False
    result = await h.full_flow(world, "SV001", ["IT101", "IT102"])
    (dead,) = world.bus.dlq["finance.registration.in"]
    assert dead.headers["x-error-code"] == "MISSING_RATE" and dead.headers["x-error-category"] == "BUSINESS"
    assert not world.bus.retry["finance.registration.in"]  # lỗi nghiệp vụ không retry (MR-01)
    assert await h.receivables(world) == [] and await h.notifications(world) == []
    view = await logstore.transaction_view(world.integration_sf, result["transactionId"])
    assert view["status"] == "IN_DLQ"
    async with world.finance_sf() as s, s.begin():
        rate = (await s.execute(select(TuitionRate).where(TuitionRate.courseType == "PRACTICE"))).scalar_one()
        rate.active = True
    world.bus.replay_dlq("finance.registration.in")
    await world.bus.drain(include_retries=True)
    (receivable,) = await h.receivables(world)
    assert receivable.totalAmount == 2_800_000
    assert (await h.notifications(world))[0].status == "SENT"


async def test_TC08a_Notification_lỗi_tạm_thời_retry_rồi_SENT_khoản_thu_giữ_nguyên(world):
    world.sender.fail_times = 2
    await h.full_flow(world, "SV001", ["IT101", "IT102"])
    (receivable,) = await h.receivables(world)
    (notification,) = await h.notifications(world)
    assert receivable.totalAmount == 2_800_000
    assert notification.status == "SENT" and notification.attemptCount == 3
    assert len(world.sender.sent) == 1


async def test_TC08a_hết_lượt_retry_vào_DLQ_khoản_thu_vẫn_đúng(world):
    world.sender.fail_times = 99
    await h.full_flow(world, "SV001", ["IT101", "IT102"])
    assert len(world.bus.dlq["notification.receivable.in"]) == 1
    (receivable,) = await h.receivables(world)
    assert receivable.totalAmount == 2_800_000
    assert (await h.notifications(world))[0].status == "FAILED"
    world.sender.fail_times = 0
    world.bus.replay_dlq("notification.receivable.in")
    await world.bus.drain(include_retries=True)
    assert (await h.notifications(world))[0].status == "SENT" and len(world.sender.sent) == 1


async def test_TC08b_thiếu_liên_hệ_FAILED_DLQ_ngay_sửa_rồi_phát_lại(world):
    async with world.notification_sf() as s, s.begin():
        contact = (await s.execute(select(RecipientContact).where(RecipientContact.studentId == "SV001"))).scalar_one()
        contact.email = None
    await h.full_flow(world, "SV001", ["IT101", "IT102"])
    (dead,) = world.bus.dlq["notification.receivable.in"]
    assert dead.headers["x-error-code"] == "MISSING_CONTACT" and not world.bus.retry["notification.receivable.in"]
    (notification,) = await h.notifications(world)
    assert (notification.status, notification.failureReason) == ("FAILED", "MISSING_CONTACT")
    assert (await h.receivables(world))[0].totalAmount == 2_800_000  # BR-13: không hoàn tác khoản thu
    async with world.notification_sf() as s, s.begin():
        contact = (await s.execute(select(RecipientContact).where(RecipientContact.studentId == "SV001"))).scalar_one()
        contact.email = "sv001@sandbox.local"
    world.bus.replay_dlq("notification.receivable.in")
    await world.bus.drain(include_retries=True)
    notifications = await h.notifications(world)
    assert len(notifications) == 1 and notifications[0].status == "SENT"  # dùng lại bản ghi theo sourceEventId


GOOD = {"eventId": "evt-9001", "transactionId": "trx-20261126-9001", "type": "RegistrationConfirmed",
        "version": "1.0", "timestamp": "2026-11-26T09:30:00Z",
        "payload": {"studentId": "SV001", "semester": "2026-1",
                    "courses": [{"courseId": "IT101", "credits": 3, "type": "THEORY"}]}}


def bad(**changes):
    doc = json.loads(json.dumps(GOOD))
    for key, value in changes.items():
        if value is KeyError:
            doc.pop(key, None)
        else:
            doc[key] = value
    return doc


async def test_TC09_payload_sai_hợp_đồng_vào_DLQ_ngay_không_tới_Finance(world):
    cases = [bad(payload={"studentId": "SV001", "semester": "2026-1"}),
             bad(payload={"studentId": "SV001", "semester": "2026-1",
                          "courses": [{"courseId": "IT101", "credits": "3", "type": "THEORY"}]}),
             bad(version="2.0"),
             bad(transactionId=KeyError)]
    for doc in cases:
        world.bus.queues["il.registration.in"].append(FakeMessage(json.dumps(doc).encode()))
    world.bus.queues["il.registration.in"].append(FakeMessage(b"{khong phai json"))
    await world.bus.drain(include_retries=True)
    dead = world.bus.dlq["il.registration.in"]
    assert len(dead) == 5 and all(m.headers["x-error-category"] == "BUSINESS" for m in dead)
    assert [m.headers["x-error-code"] for m in dead] == ["SCHEMA_INVALID", "SCHEMA_INVALID", "UNSUPPORTED_VERSION",
                                                         "SCHEMA_INVALID", "BAD_JSON"]
    assert not world.bus.queues["finance.registration.in"] and not world.bus.retry["il.registration.in"]
    assert await h.receivables(world) == []


async def test_TC09_log_sai_hợp_đồng_không_có_giá_trị_nhạy_cảm(world):
    doc = bad(payload={"studentId": "SV001", "semester": "2026-1", "email": "x@y.z",
                       "courses": [{"courseId": "IT101", "credits": 3, "type": "THEORY"}]})
    world.bus.queues["il.registration.in"].append(FakeMessage(json.dumps(doc).encode()))
    await world.bus.drain()
    view = await logstore.transaction_view(world.integration_sf, doc["transactionId"])
    assert "REJECTED" in [s["step"] for s in view["steps"]] and "x@y.z" not in str(view)
