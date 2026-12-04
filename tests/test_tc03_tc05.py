"""TC-03 chống trùng và thứ tự; TC-04 hủy chưa thanh toán; TC-05 thay đổi sau thanh toán."""
import copy
import json

from sqlalchemy import select

from finance_app.models import Receivable, ProcessedEvent, TuitionRate
from integration_app import logstore
from tests import helpers as h
from tests.harness import FakeMessage


async def test_TC03a_gửi_lại_cùng_eventId_chỉ_một_khoản_thu(world):
    await h.full_flow(world, "SV001", ["IT101", "IT102"])
    forwarded = [env for ex, rk, env in world.bus.published if rk == "finance.registration"][0]
    world.bus.queues["finance.registration.in"].append(FakeMessage(json.dumps(forwarded).encode()))
    await world.bus.drain(include_retries=True)
    assert len(await h.receivables(world)) == 1
    assert len(await h.notifications(world)) == 1
    async with world.integration_sf() as s:
        view = await logstore.transaction_view(world.integration_sf, forwarded["transactionId"])
    assert "SKIPPED" in [x["step"] for x in view["steps"]]


async def test_TC03b_đăng_ký_thêm_cập_nhật_cùng_một_bản_ghi(world):
    await h.full_flow(world, "SV001", ["IT101", "IT102"])
    (first,) = await h.receivables(world)
    await h.full_flow(world, "SV001", ["IT103"])
    (second,) = await h.receivables(world)
    assert second.receivableId == first.receivableId and second.totalAmount == 4_300_000
    assert len(await h.notifications(world)) == 2


async def test_TC03c_sự_kiện_cũ_đến_muộn_bị_bỏ_qua(world):
    await h.register(world, "SV001", ["IT101", "IT102"])
    await h.register(world, "SV001", ["IT103"])
    rows = await h.outbox(world)
    await h.relay(world)
    # Đưa sự kiện mới trước, sự kiện cũ sau
    world.bus.queues["il.registration.in"].reverse()
    await world.bus.drain(include_retries=True)
    (receivable,) = await h.receivables(world)
    assert receivable.totalAmount == 4_300_000  # không bị snapshot cũ ghi đè (BR-09)
    async with world.finance_sf() as s:
        outcomes = {p.outcome for p in (await s.execute(select(ProcessedEvent))).scalars().all()}
    assert "SKIPPED_STALE" in outcomes


async def test_TC03_xử_lý_lặp_nhiều_lần_không_nhân_đôi_dòng(world):
    await h.full_flow(world, "SV001", ["IT101", "IT102"])
    (receivable,) = await h.receivables(world)
    assert len(await h.items(world, receivable.receivableId)) == 2


async def test_TC04_hủy_một_phần_hủy_hết_đăng_ký_lại(world):
    await h.full_flow(world, "SV001", ["IT101", "IT102", "IT103"])
    (r0,) = await h.receivables(world)
    assert r0.totalAmount == 4_300_000
    await h.cancel(world, "SV001", ["IT102"]); await h.relay(world); await world.bus.drain(include_retries=True)
    (r1,) = await h.receivables(world)
    assert (r1.totalAmount, r1.status) == (3_000_000, "UNPAID")
    await h.cancel(world, "SV001", ["IT101", "IT103"]); await h.relay(world); await world.bus.drain(include_retries=True)
    (r2,) = await h.receivables(world)
    assert (r2.totalAmount, r2.status) == (0, "CANCELLED")
    await h.full_flow(world, "SV001", ["IT101"])
    (r3,) = await h.receivables(world)
    assert r3.receivableId == r0.receivableId and (r3.totalAmount, r3.status) == (1_500_000, "UNPAID")
    assert len(await h.notifications(world)) == 4  # mỗi thay đổi một thông báo


async def test_TC04_giữ_unitPrice_cũ_khi_đơn_giá_đã_sửa(world):
    await h.full_flow(world, "SV001", ["IT101"])
    async with world.finance_sf() as s, s.begin():
        rate = (await s.execute(select(TuitionRate).where(TuitionRate.courseType == "THEORY"))).scalar_one()
        rate.unitPrice = 600000
    await h.full_flow(world, "SV001", ["IT103"])
    (receivable,) = await h.receivables(world)
    prices = {i.courseId: i.unitPrice for i in await h.items(world, receivable.receivableId)}
    assert prices == {"IT101": 500000, "IT103": 600000}


async def test_TC04_hủy_một_học_phần_không_ở_trạng_thái_CONFIRMED_bị_từ_chối_trọn_gói(world):
    import pytest
    from academic_app.registration_service import RejectedError
    await h.register(world, "SV001", ["IT101"])
    with pytest.raises(RejectedError):
        await h.cancel(world, "SV001", ["IT101", "IT102"])
    assert len(await h.outbox(world)) == 1  # chỉ có Outbox của lần đăng ký


async def test_TC05_thay_đổi_sau_thanh_toán_chỉ_đánh_dấu_thủ_công(world):
    await h.full_flow(world, "SV001", ["IT101", "IT102", "IT103"])
    async with world.finance_sf() as s, s.begin():
        (r,) = (await s.execute(select(Receivable))).scalars().all()
        r.status = "PAID"
    before = len(await h.notifications(world))
    await h.cancel(world, "SV001", ["IT102"]); await h.relay(world); await world.bus.drain(include_retries=True)
    (after,) = await h.receivables(world)
    assert (after.totalAmount, after.status, after.needsManualReview) == (4_300_000, "PAID", True)
    assert len(await h.notifications(world)) == before  # BR-05, BR-07: không gửi thông báo
    await h.full_flow(world, "SV001", ["IT102"])  # đăng ký thêm sau khi đã đóng
    (again,) = await h.receivables(world)
    assert (again.totalAmount, again.status) == (4_300_000, "PAID")
    assert len(await h.notifications(world)) == before
