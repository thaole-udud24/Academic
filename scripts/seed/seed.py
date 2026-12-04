"""Nạp dữ liệu demo qua API (FR-07): học phần, sinh viên, đơn giá, liên hệ. Chạy lại được nhiều lần."""
import os
import time

import httpx

ACADEMIC, FINANCE, NOTIFICATION = (os.environ[k] for k in ("ACADEMIC_URL", "FINANCE_URL", "NOTIFICATION_URL"))
HEADERS = {"X-API-Key": os.environ["API_KEY_SERVICE"]}
SEMESTER = os.environ.get("SEED_SEMESTER", "2026-1")
STUDENTS = int(os.environ.get("SEED_STUDENTS", "1000"))

COURSES = [
    {"courseId": "IT101", "courseName": "Nhập môn lập trình", "credits": 3, "courseType": "THEORY",
     "capacity": 100000, "scheduleSlot": "T2-S1"},
    {"courseId": "IT102", "courseName": "Thực hành lập trình", "credits": 2, "courseType": "PRACTICE",
     "capacity": 100000, "scheduleSlot": "T3-S1"},
    {"courseId": "IT103", "courseName": "Cấu trúc dữ liệu", "credits": 3, "courseType": "THEORY",
     "capacity": 100000, "scheduleSlot": "T4-S1"},
    {"courseId": "IT201", "courseName": "Cơ sở dữ liệu", "credits": 3, "courseType": "THEORY",
     "capacity": 100000, "scheduleSlot": "T5-S1", "prerequisites": ["IT101"]},
    {"courseId": "IT104", "courseName": "Trùng lịch với IT101", "credits": 2, "courseType": "THEORY",
     "capacity": 100000, "scheduleSlot": "T2-S1"},
    {"courseId": "IT301", "courseName": "Lớp ít chỗ", "credits": 3, "courseType": "THEORY",
     "capacity": 2, "scheduleSlot": "T6-S1"},
]


def students() -> list[dict]:
    out = []
    for n in range(1, STUDENTS + 1):
        sid = f"SV{n:03d}"
        out.append({"studentId": sid, "fullName": f"Sinh viên {n:03d}", "email": f"{sid.lower()}@sandbox.local",
                    "phone": f"09{n:08d}"[:10], "completedCourses": ["IT101"] if n == 2 else []})
    return out


def post(client: httpx.Client, url: str, body) -> None:
    for _ in range(30):
        try:
            response = client.post(url, json=body, headers=HEADERS, timeout=30)
            response.raise_for_status()
            return
        except httpx.HTTPError:
            time.sleep(1)
    raise SystemExit(f"Không gọi được {url}")


def main() -> None:
    with httpx.Client() as client:
        for course in COURSES:
            post(client, f"{ACADEMIC}/courses", course)
        batch = students()
        for i in range(0, len(batch), 200):
            post(client, f"{ACADEMIC}/students/bulk", batch[i:i + 200])
        for course_type, key in (("THEORY", "SEED_RATE_THEORY"), ("PRACTICE", "SEED_RATE_PRACTICE")):
            post(client, f"{FINANCE}/rates", {"semester": SEMESTER, "courseType": course_type,
                                              "unitPrice": int(os.environ[key]), "active": True})
        contacts = client.get(f"{ACADEMIC}/contacts/export", headers=HEADERS, timeout=60)
        contacts.raise_for_status()
        rows = contacts.json()
        for i in range(0, len(rows), 200):  # nạp liên hệ theo lô (BL-12)
            post(client, f"{NOTIFICATION}/contacts/bulk", rows[i:i + 200])
    print(f"seed xong: {len(COURSES)} học phần, {STUDENTS} sinh viên, đơn giá {SEMESTER}")


if __name__ == "__main__":
    main()
