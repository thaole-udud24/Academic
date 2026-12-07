"""scripts/dlq_drill.py: diễn tập runbook Bước 12 (OP-01 → OP-02 → OP-04 → khắc phục → OP-03) trên hệ thống thật.

Tạo một message lỗi nghiệp vụ thật theo TC-07: sinh viên đăng ký ở học kỳ chưa có đơn giá
(mặc định 2026-2), Finance trả lỗi MISSING_RATE và message vào finance.registration.in.dlq ngay, không retry.
Sau đó làm đúng các bước runbook và ghi từng bước ra docs/ket-qua/dlq_drill.json.

    python scripts/dlq_drill.py --student SV950 --semester 2026-2
Mỗi học kỳ chỉ diễn tập được một lần vì bước khắc phục đã thêm đơn giá; lần sau đổi --semester (ví dụ 2027-1).
"""
import argparse
import json
import pathlib
import time
from datetime import datetime

import httpx
import jwt

ROOT = pathlib.Path(__file__).resolve().parent.parent
DLQ = "finance.registration.in.dlq"


def secret() -> str:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("JWT_SECRET="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("Không tìm thấy JWT_SECRET trong .env")


def bearer(role: str, sub: str) -> dict:
    now = int(time.time())
    tok = jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 3600}, secret(), algorithm="HS256")
    return {"Authorization": f"Bearer {tok}"}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--student", default="SV950")
    p.add_argument("--semester", default="2026-2")
    p.add_argument("--academic", default="http://localhost:8001")
    p.add_argument("--finance", default="http://localhost:8002")
    p.add_argument("--integration", default="http://localhost:8004")
    p.add_argument("--out", default=str(ROOT / "docs" / "ket-qua" / "dlq_drill.json"))
    a = p.parse_args()

    admin, staff, student = bearer("INTEGRATION_ADMIN", "ops"), bearer("FINANCE_STAFF", "FS01"), bearer("STUDENT", a.student)
    steps = []

    def record(code: str, title: str, request: str, response) -> object:
        body = response.json() if hasattr(response, "json") else response
        steps.append({"step": code, "title": title, "request": request,
                      "at": datetime.now().astimezone().isoformat(timespec="seconds"), "response": body})
        print(f"\n=== {code} – {title}\n$ {request}\n{json.dumps(body, ensure_ascii=False, indent=2)}")
        return body

    def wait_dlq(expected: int, timeout: float = 30) -> list:
        deadline = time.monotonic() + timeout
        while True:
            summary = c.get(f"{a.integration}/dlq", headers=admin).json()
            count = next((q.get("messages", q.get("count", 0)) for q in summary if q.get("queue") == DLQ), 0)
            if count >= expected or time.monotonic() > deadline:
                return summary
            time.sleep(1)

    def transaction(trx: str, until: str | None = None, timeout: float = 30) -> httpx.Response:
        deadline = time.monotonic() + timeout
        while True:
            resp = c.get(f"{a.integration}/transactions/{trx}", headers=admin)
            if until is None or (resp.status_code == 200 and resp.json()["status"] == until) \
                    or time.monotonic() > deadline:
                return resp
            time.sleep(1)

    with httpx.Client(timeout=30) as c:
        before = c.get(f"{a.integration}/dlq", headers=admin).json()
        start = next((q.get("messages", q.get("count", 0)) for q in before if q.get("queue") == DLQ), 0)
        record("Chuẩn bị", f"Đơn giá hiện có (chưa có học kỳ {a.semester})", "GET :8002/rates",
               c.get(f"{a.finance}/rates", headers=staff))
        reg = record("Tạo lỗi", f"{a.student} đăng ký IT101 ở học kỳ {a.semester} (chưa có đơn giá)",
                     "POST :8001/registrations",
                     c.post(f"{a.academic}/registrations", headers=student,
                            json={"studentId": a.student, "semester": a.semester, "courseIds": ["IT101"]}))
        trx = reg["transactionId"]
        record("OP-01", "Theo dõi DLQ: phát hiện message mới", "GET :8004/dlq", wait_dlq(start + 1))
        record("OP-01", "Cảnh báo", "GET :8004/alerts", c.get(f"{a.integration}/alerts", headers=admin))
        record("OP-02", "Xem nội dung DLQ (không xóa message)", f"GET :8004/dlq/{DLQ}",
               c.get(f"{a.integration}/dlq/{DLQ}", headers=admin))
        record("OP-04", "Tra cứu giao dịch trước khi phát lại", f"GET :8004/transactions/{trx}",
               transaction(trx))
        record("Khắc phục", f"Cán bộ Tài chính thêm đơn giá THEORY cho {a.semester}", "POST :8002/rates",
               c.post(f"{a.finance}/rates", headers=staff,
                      json={"semester": a.semester, "courseType": "THEORY", "unitPrice": 500000, "active": True}))
        record("OP-03", "Phát lại message DLQ", "POST :8004/dlq/replay",
               c.post(f"{a.integration}/dlq/replay", headers=admin, json={"queue": DLQ, "count": 10}))
        record("Kiểm tra", "Giao dịch sau khi phát lại", f"GET :8004/transactions/{trx}",
               transaction(trx, until="NOTIFIED"))
        record("Kiểm tra", "Khoản thu đã được tạo", f"GET :8002/receivables?studentId={a.student}&semester={a.semester}",
               c.get(f"{a.finance}/receivables", headers=staff,
                     params={"studentId": a.student, "semester": a.semester}))
        record("Kiểm tra", "DLQ đã trống", "GET :8004/dlq", c.get(f"{a.integration}/dlq", headers=admin))

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"transactionId": trx, "steps": steps}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nĐã ghi {out}")


if __name__ == "__main__":
    main()
