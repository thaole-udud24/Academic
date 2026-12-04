"""TC-01 luồng thành công đầu cuối; TC-02 điều kiện đăng ký."""
import pytest
from sqlalchemy import select

from academic_app.registration_service import RejectedError
from academic_app.models import CompletedCourse, Course
from integration_app import logstore
from tests import helpers as h


async def test_TC01_luồng_thành_công_đầu_cuối(world):
    result = await h.full_flow(world, "SV001", ["IT101", "IT102"])
    (receivable,) = await h.receivables(world)
    assert (receivable.totalAmount, receivable.status) == (2_800_000, "UNPAID")
    assert receivable.dueDate is not None
    (notification,) = await h.notifications(world)
    assert notification.status == "SENT"
    (to, subject, body), = world.sender.sent
    assert to == "sv001@sandbox.local" and "2.800.000" in body and "2026-1" in subject
    view = await logstore.transaction_view(world.integration_sf, result["transactionId"])
    steps = [s["step"] for s in view["steps"]]
    for expected in ("OUTBOX_WRITTEN", "PUBLISHED", "VALIDATED", "TRANSFORMED", "FORWARDED",
                     "RECEIVABLE_APPLIED", "RESULT_PUBLISHED", "NOTIFICATION_SENT"):
        assert expected in steps
    assert view["status"] == "NOTIFIED"
    systems = {s["sourceSystem"] for s in view["steps"]}
    assert systems == {"academic", "integration", "finance", "notification"}


async def test_TC01_log_không_chứa_dữ_liệu_cá_nhân(world):  # SR-03
    result = await h.full_flow(world, "SV001", ["IT101", "IT102"])
    view = await logstore.transaction_view(world.integration_sf, result["transactionId"])
    blob = str(view) + str(world.bus.published)
    assert "sv001@sandbox.local" not in blob and "Sinh viên 001" not in blob and "0900000001" not in blob


async def test_TC01_mọi_thông_điệp_mang_transactionId_không_đổi(world):  # IR-04
    result = await h.full_flow(world, "SV001", ["IT101"])
    assert world.bus.published
    assert {env["transactionId"] for _, _, env in world.bus.published} == {result["transactionId"]}


async def test_TC02_vi_phạm_tiên_quyết_bị_từ_chối_không_có_sự_kiện(world):
    with pytest.raises(RejectedError) as error:
        await h.register(world, "SV001", ["IT201"])
    assert any(r.startswith("PREREQUISITE_NOT_MET") for r in error.value.reasons)
    assert await h.outbox(world) == []


async def test_TC02_đạt_tiên_quyết_khi_đã_hoàn_thành(world):
    result = await h.register(world, "SV002", ["IT201"])
    assert result["status"] == "CONFIRMED"


async def test_TC02_trùng_lịch_bị_từ_chối(world):
    with pytest.raises(RejectedError) as error:
        await h.register(world, "SV001", ["IT101", "IT104"])
    assert any(r.startswith("SCHEMA") is False and "SCHEDULE_CONFLICT" in r for r in error.value.reasons)


async def test_TC02_hết_sĩ_số_giữ_chỗ_nguyên_tử(world):
    await h.register(world, "SV001", ["IT301"])
    await h.register(world, "SV002", ["IT301"])
    with pytest.raises(RejectedError) as error:
        await h.register(world, "SV003", ["IT301"])
    assert error.value.reasons == ["CAPACITY_FULL:IT301"]
    async with world.academic_sf() as s:
        assert (await s.get(Course, "IT301")).seatsTaken == 2  # không vượt sĩ số


async def test_TC02_từ_chối_trọn_gói_không_giữ_chỗ_và_không_có_Outbox(world):
    with pytest.raises(RejectedError):
        await h.register(world, "SV001", ["IT101", "IT999"])
    async with world.academic_sf() as s:
        assert (await s.get(Course, "IT101")).seatsTaken == 0
    assert await h.outbox(world) == []


async def test_TC02_đổi_cấu_hình_rồi_kiểm_tra_lại(world):
    with pytest.raises(RejectedError):
        await h.register(world, "SV001", ["IT201"])
    async with world.academic_sf() as s, s.begin():
        s.add(CompletedCourse(studentId="SV001", courseId="IT101"))
    assert (await h.register(world, "SV001", ["IT201"]))["status"] == "CONFIRMED"


async def test_FR02_mỗi_giao_dịch_có_đúng_một_Outbox_và_timestamp_tăng_dần(world):
    await h.register(world, "SV001", ["IT101"])
    await h.register(world, "SV001", ["IT102"])
    rows = await h.outbox(world)
    assert [r.type for r in rows] == ["RegistrationConfirmed", "RegistrationConfirmed"]
    assert rows[0].timestamp < rows[1].timestamp  # BL-16
    assert len(rows[1].payload["courses"]) == 2  # snapshot đầy đủ (BL-15)
