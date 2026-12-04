"""Biến đổi tại Integration Layer: TF-01, TF-02 (đăng ký, hủy → Finance), TF-03 (khoản thu → Notification), TF-04 (ánh xạ tên)."""
import copy

TEMPLATE_BY_CHANGE = {"CREATED": "RECEIVABLE_CREATED", "UPDATED": "RECEIVABLE_UPDATED",
                      "REACTIVATED": "RECEIVABLE_REACTIVATED", "CANCELLED": "RECEIVABLE_CANCELLED"}
CHANGE_KIND = {"RegistrationConfirmed": "CONFIRMED", "RegistrationCancelled": "CANCELLED"}


def _course_item(course: dict) -> dict:
    # TF-04: payload.courses[].type -> courseType
    return {"courseId": course["courseId"], "credits": course["credits"], "courseType": course["type"]}


def registration_to_finance(envelope: dict) -> dict:
    """TF-01 (RegistrationConfirmed) và TF-02 (RegistrationCancelled): giữ eventId, transactionId, timestamp."""
    out = copy.deepcopy({k: envelope[k] for k in ("eventId", "transactionId", "type", "version", "timestamp")})
    payload = envelope["payload"]
    out["payload"] = {"studentId": payload["studentId"], "semester": payload["semester"],
                      "changeKind": CHANGE_KIND[envelope["type"]],
                      "items": [_course_item(c) for c in payload["courses"]]}
    return out


def receivable_to_notification(envelope: dict) -> dict:
    """TF-03: ReceivableCreated -> dữ liệu thông báo; TF-04: lastEventAt đã được đặt tên updatedAt, chọn mẫu theo changeType."""
    out = {k: envelope[k] for k in ("eventId", "transactionId", "type", "version", "timestamp")}
    p = envelope["payload"]
    out["payload"] = {"studentId": p["studentId"], "semester": p["semester"],
                      "templateCode": TEMPLATE_BY_CHANGE[p["changeType"]], "amountVnd": p["totalAmount"],
                      "currency": p["currency"], "dueDate": p["dueDate"], "amountUpdatedAt": p["updatedAt"],
                      "receivableStatus": p["status"]}
    return out
