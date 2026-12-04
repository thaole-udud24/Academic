"""Hợp đồng dữ liệu và biến đổi (IR-02, IR-03, IR-04, DQ-01, DQ-02)."""
import copy

import pytest

from integration_app import transformer, validator

CONFIRMED = {
    "eventId": "evt-0001", "transactionId": "trx-20261126-0001", "type": "RegistrationConfirmed", "version": "1.0",
    "timestamp": "2026-11-26T09:30:00Z",
    "payload": {"studentId": "SV001", "semester": "2026-1",
                "courses": [{"courseId": "IT101", "credits": 3, "type": "THEORY"},
                            {"courseId": "IT102", "credits": 2, "type": "PRACTICE"}]},
}
RECEIVABLE = {
    "eventId": "evt-0001-R", "transactionId": "trx-20261126-0001", "type": "ReceivableCreated", "version": "1.0",
    "timestamp": "2026-11-26T09:30:00.425Z",
    "payload": {"receivableId": "b7e1c2d4", "studentId": "SV001", "semester": "2026-1", "totalAmount": 2800000,
                "currency": "VND", "status": "UNPAID", "dueDate": "2026-12-11",
                "updatedAt": "2026-11-26T09:30:00.000Z", "changeType": "CREATED"},
}


def test_mẫu_thông_điệp_của_đề_bài_hợp_lệ():
    validator.validate_event(CONFIRMED)
    validator.validate_event(RECEIVABLE)


def mutate(path, value, base=CONFIRMED):
    doc = copy.deepcopy(base)
    target = doc
    for key in path[:-1]:
        target = target[key]
    if value is KeyError:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return doc


@pytest.mark.parametrize("doc", [
    mutate(["payload", "studentId"], KeyError),
    mutate(["payload", "studentId"], "XX1"),
    mutate(["payload", "semester"], "2026-4"),
    mutate(["payload", "courses"], []),
    mutate(["payload", "courses", 0, "credits"], "3"),
    mutate(["payload", "courses", 0, "credits"], 0),
    mutate(["payload", "courses", 0, "type"], "LAB"),
    mutate(["transactionId"], KeyError),
    mutate(["timestamp"], "26/11/2026"),
    mutate(["payload", "extra"], 1),
])
def test_sai_schema_bị_từ_chối(doc):
    with pytest.raises(validator.SchemaError) as error:
        validator.validate_event(doc)
    assert error.value.code == "SCHEMA_INVALID"


def test_phiên_bản_không_hỗ_trợ():
    with pytest.raises(validator.SchemaError) as error:
        validator.validate_event(mutate(["version"], "2.0"))
    assert error.value.code == "UNSUPPORTED_VERSION"


def test_thông_điệp_hủy_cho_phép_snapshot_rỗng():
    cancelled = copy.deepcopy(CONFIRMED)
    cancelled["type"], cancelled["payload"]["courses"] = "RegistrationCancelled", []
    validator.validate_event(cancelled)


def test_lỗi_không_chứa_giá_trị_dữ_liệu():
    with pytest.raises(validator.SchemaError) as error:
        validator.validate_event(mutate(["payload", "studentId"], "bí-mật-123"))
    assert "bí-mật-123" not in error.value.detail


def test_TF01_đăng_ký_sang_định_dạng_Finance_và_TF04_đổi_tên_trường():
    out = transformer.registration_to_finance(CONFIRMED)
    assert out["eventId"] == "evt-0001" and out["transactionId"] == CONFIRMED["transactionId"]
    assert out["payload"] == {"studentId": "SV001", "semester": "2026-1", "changeKind": "CONFIRMED",
                              "items": [{"courseId": "IT101", "credits": 3, "courseType": "THEORY"},
                                        {"courseId": "IT102", "credits": 2, "courseType": "PRACTICE"}]}


def test_TF02_hủy_giữ_snapshot_còn_lại():
    cancelled = copy.deepcopy(CONFIRMED)
    cancelled["type"], cancelled["payload"]["courses"] = "RegistrationCancelled", []
    out = transformer.registration_to_finance(cancelled)
    assert out["payload"]["changeKind"] == "CANCELLED" and out["payload"]["items"] == []


def test_TF03_khoản_thu_sang_dữ_liệu_thông_báo_chọn_mẫu_theo_changeType():
    out = transformer.receivable_to_notification(RECEIVABLE)
    assert out["payload"]["templateCode"] == "RECEIVABLE_CREATED"
    assert out["payload"]["amountVnd"] == 2800000 and out["payload"]["dueDate"] == "2026-12-11"
    assert out["eventId"] == "evt-0001-R"


def _target(name):
    import json
    import pathlib
    from jsonschema import Draft202012Validator
    path = pathlib.Path(__file__).resolve().parents[1] / "schemas" / f"{name}-1.0.json"
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def test_đầu_ra_TF01_TF02_TF03_đạt_schema_định_dạng_đích():
    _target("FinanceRegistrationConfirmed").validate(transformer.registration_to_finance(CONFIRMED))
    cancelled = copy.deepcopy(CONFIRMED)
    cancelled["type"], cancelled["payload"]["courses"] = "RegistrationCancelled", []
    _target("FinanceRegistrationCancelled").validate(transformer.registration_to_finance(cancelled))
    for change in ("CREATED", "UPDATED", "REACTIVATED", "CANCELLED"):
        doc = copy.deepcopy(RECEIVABLE)
        doc["payload"]["changeType"] = change
        _target("NotificationReceivable").validate(transformer.receivable_to_notification(doc))
