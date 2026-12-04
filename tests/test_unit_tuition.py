"""Công thức học phí và quy tắc khoản thu (BR-01, BR-03, BR-04, BR-06, BR-07, BR-11, BR-12)."""
from datetime import datetime, timezone

import pytest

from finance_app import tuition

RATES = {"THEORY": 500000, "PRACTICE": 650000}
NOW = datetime(2026, 11, 26, 9, 30, tzinfo=timezone.utc)
IT101 = {"courseId": "IT101", "credits": 3, "courseType": "THEORY"}
IT102 = {"courseId": "IT102", "credits": 2, "courseType": "PRACTICE"}
IT103 = {"courseId": "IT103", "credits": 3, "courseType": "THEORY"}


def test_ví_dụ_Bước_3_năm_bước_liên_tiếp():
    r1 = tuition.apply_snapshot(None, [IT101, IT102], RATES, NOW)
    assert (r1.state.totalAmount, r1.state.status, r1.changeType) == (2_800_000, "UNPAID", "CREATED")
    r2 = tuition.apply_snapshot(r1.state, [IT101, IT102, IT103], RATES, NOW)
    assert (r2.state.totalAmount, r2.changeType) == (4_300_000, "UPDATED")
    r3 = tuition.apply_snapshot(r2.state, [IT101, IT103], RATES, NOW)
    assert r3.state.totalAmount == 3_000_000
    r4 = tuition.apply_snapshot(r3.state, [], RATES, NOW)
    assert (r4.state.totalAmount, r4.state.status, r4.changeType) == (0, "CANCELLED", "CANCELLED")
    r5 = tuition.apply_snapshot(r4.state, [IT101], RATES, NOW)
    assert (r5.state.totalAmount, r5.state.status, r5.changeType) == (1_500_000, "UNPAID", "REACTIVATED")


def test_hạn_nộp_theo_ngày_UTC7_cộng_15_ngày_và_giữ_khi_cập_nhật():
    first = tuition.apply_snapshot(None, [IT101], RATES, NOW)
    assert first.state.dueDate.isoformat() == "2026-12-11"
    later = datetime(2026, 12, 1, tzinfo=timezone.utc)
    updated = tuition.apply_snapshot(first.state, [IT101, IT102], RATES, later)
    assert updated.state.dueDate.isoformat() == "2026-12-11"  # BR-12: cập nhật khác không đổi hạn
    cancelled = tuition.apply_snapshot(updated.state, [], RATES, later)
    reactivated = tuition.apply_snapshot(cancelled.state, [IT101], RATES, later)
    assert reactivated.state.dueDate.isoformat() == "2026-12-16"


def test_BR07_khoản_đã_thanh_toán_không_đổi_tiền_và_bật_cờ_thủ_công():
    paid = tuition.apply_snapshot(None, [IT101, IT102, IT103], RATES, NOW).state
    paid.status = "PAID"
    result = tuition.apply_snapshot(paid, [IT101, IT103], RATES, NOW)
    assert result.state.totalAmount == 4_300_000 and result.state.status == "PAID"
    assert result.state.needsManualReview and result.changeType is None and not result.should_notify


def test_BR11_giữ_đơn_giá_cũ_cho_dòng_không_đổi():
    first = tuition.apply_snapshot(None, [IT101], RATES, NOW).state
    second = tuition.apply_snapshot(first, [IT101, IT103], {"THEORY": 600000, "PRACTICE": 650000}, NOW)
    prices = {line.courseId: line.unitPrice for line in second.state.lines}
    assert prices == {"IT101": 500000, "IT103": 600000}
    assert second.state.totalAmount == 3 * 500000 + 3 * 600000


def test_BR06_thiếu_đơn_giá():
    with pytest.raises(tuition.MissingRate):
        tuition.apply_snapshot(None, [IT101, IT102], {"THEORY": 500000}, NOW)


def test_BR06_thiếu_đơn_giá_không_ảnh_hưởng_dòng_cũ_đã_có_giá():
    first = tuition.apply_snapshot(None, [IT101, IT102], RATES, NOW).state
    again = tuition.apply_snapshot(first, [IT101, IT102], {}, NOW)  # không dòng mới nào cần giá
    assert again.state.totalAmount == 2_800_000
