"""Sinh JSON Schema draft 2020-12 cho từng sự kiện vào thư mục schemas/ (IR-02)."""
import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parent.parent / "schemas"
TS = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z$"
STUDENT = {"type": "string", "pattern": "^SV[0-9]{3,8}$"}
SEMESTER = {"type": "string", "pattern": "^[0-9]{4}-[123]$"}
COURSE = {"type": "object", "additionalProperties": False, "required": ["courseId", "credits", "type"],
          "properties": {"courseId": {"type": "string", "pattern": "^[A-Z]{2,4}[0-9]{3}$"},
                         "credits": {"type": "integer", "minimum": 1},
                         "type": {"type": "string", "enum": ["THEORY", "PRACTICE"]}}}


def envelope(type_: str, payload: dict) -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"urn:thht:{type_}:1.0",
        "title": f"{type_} 1.0",
        "type": "object",
        "additionalProperties": False,
        "required": ["eventId", "transactionId", "type", "version", "timestamp", "payload"],
        "properties": {
            "eventId": {"type": "string", "pattern": "^evt-[0-9A-Za-z_-]+$"},
            "transactionId": {"type": "string", "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"},
            "type": {"const": type_},
            "version": {"const": "1.0"},
            "timestamp": {"type": "string", "pattern": TS},
            "payload": payload,
        },
    }


def obj(required: list[str], properties: dict) -> dict:
    return {"type": "object", "additionalProperties": False, "required": required, "properties": properties}


schemas = {
    "RegistrationConfirmed": obj(["studentId", "semester", "courses"], {
        "studentId": STUDENT, "semester": SEMESTER,
        "courses": {"type": "array", "minItems": 1, "uniqueItems": True, "items": COURSE}}),
    "RegistrationCancelled": obj(["studentId", "semester", "courses"], {
        "studentId": STUDENT, "semester": SEMESTER,
        "courses": {"type": "array", "minItems": 0, "uniqueItems": True, "items": COURSE}}),
    "ReceivableCreated": obj(["receivableId", "studentId", "semester", "totalAmount", "currency", "status",
                              "dueDate", "updatedAt", "changeType"], {
        "receivableId": {"type": "string", "minLength": 1}, "studentId": STUDENT, "semester": SEMESTER,
        "totalAmount": {"type": "integer", "minimum": 0}, "currency": {"const": "VND"},
        "status": {"type": "string", "enum": ["UNPAID", "CANCELLED", "PAID"]},
        "dueDate": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
        "updatedAt": {"type": "string", "pattern": TS},
        "changeType": {"type": "string", "enum": ["CREATED", "UPDATED", "REACTIVATED", "CANCELLED"]}}),
    "NotificationSent": obj(["notificationId", "studentId", "semester", "status", "attemptCount", "sentAt"], {
        "notificationId": {"type": "string", "minLength": 1}, "studentId": STUDENT, "semester": SEMESTER,
        "status": {"const": "SENT"}, "attemptCount": {"type": "integer", "minimum": 0},
        "sentAt": {"type": "string", "pattern": TS}}),
    "NotificationFailed": obj(["notificationId", "studentId", "semester", "status", "failureReason",
                               "attemptCount"], {
        "notificationId": {"type": "string", "minLength": 1}, "studentId": STUDENT, "semester": SEMESTER,
        "status": {"const": "FAILED"}, "failureReason": {"type": "string", "minLength": 1},
        "attemptCount": {"type": "integer", "minimum": 0}}),
    "StepLogged": obj(["sourceSystem", "sourceEventId", "step", "result", "loggedAt"], {
        "sourceSystem": {"type": "string"}, "sourceEventId": {"type": "string"}, "sourceType": {"type": "string"},
        "step": {"type": "string"}, "result": {"type": "string", "enum": ["OK", "ERROR", "SKIPPED"]},
        "errorCategory": {"type": "string", "enum": ["TRANSIENT", "BUSINESS"]}, "errorCode": {"type": "string"},
        "attemptCount": {"type": "integer", "minimum": 0}, "loggedAt": {"type": "string", "pattern": TS}}),
}

ITEM = {"type": "object", "additionalProperties": False, "required": ["courseId", "credits", "courseType"],
        "properties": {"courseId": COURSE["properties"]["courseId"], "credits": {"type": "integer", "minimum": 1},
                       "courseType": {"type": "string", "enum": ["THEORY", "PRACTICE"]}}}

# Định dạng đích sau biến đổi (TF-01, TF-02, TF-03): hợp đồng đầu vào của Finance và Notification.
TARGETS = {
    "FinanceRegistrationConfirmed": ("RegistrationConfirmed", obj(["studentId", "semester", "changeKind", "items"], {
        "studentId": STUDENT, "semester": SEMESTER, "changeKind": {"const": "CONFIRMED"},
        "items": {"type": "array", "minItems": 1, "uniqueItems": True, "items": ITEM}})),
    "FinanceRegistrationCancelled": ("RegistrationCancelled", obj(["studentId", "semester", "changeKind", "items"], {
        "studentId": STUDENT, "semester": SEMESTER, "changeKind": {"const": "CANCELLED"},
        "items": {"type": "array", "minItems": 0, "uniqueItems": True, "items": ITEM}})),
    "NotificationReceivable": ("ReceivableCreated", obj(["studentId", "semester", "templateCode", "amountVnd", "currency",
                                                         "dueDate", "amountUpdatedAt", "receivableStatus"], {
        "studentId": STUDENT, "semester": SEMESTER,
        "templateCode": {"type": "string", "enum": ["RECEIVABLE_CREATED", "RECEIVABLE_UPDATED",
                                                    "RECEIVABLE_REACTIVATED", "RECEIVABLE_CANCELLED"]},
        "amountVnd": {"type": "integer", "minimum": 0}, "currency": {"const": "VND"},
        "dueDate": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
        "amountUpdatedAt": {"type": "string", "pattern": TS},
        "receivableStatus": {"type": "string", "enum": ["UNPAID", "CANCELLED", "PAID"]}})),
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, (type_, payload) in TARGETS.items():
        doc = envelope(type_, payload)
        doc["$id"], doc["title"] = f"urn:thht:target:{name}:1.0", f"{name} 1.0 (định dạng đích)"
        (OUT / f"{name}-1.0.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for name, payload in schemas.items():
        (OUT / f"{name}-1.0.json").write_text(json.dumps(envelope(name, payload), indent=2, ensure_ascii=False) + "\n",
                                              encoding="utf-8")
    generic = envelope("*", {"type": "object"})
    generic["$id"] = "urn:thht:envelope:1.0"
    generic["title"] = "Envelope 1.0"
    generic["properties"]["type"] = {"type": "string", "pattern": "^[A-Z][A-Za-z]+$"}
    generic["properties"]["version"] = {"type": "string", "pattern": "^[0-9]+\\.[0-9]+$"}
    (OUT / "envelope-1.0.json").write_text(json.dumps(generic, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("schemas:", sorted(p.name for p in OUT.glob("*.json")))
