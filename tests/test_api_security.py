"""IF-01, IF-13: xác thực và phân quyền ở API Academic (SR-01, SR-02) và hợp đồng phản hồi."""
import pathlib
import tempfile

import jwt
import pytest
from fastapi.testclient import TestClient


def token(role, sub):
    return {"Authorization": "Bearer " + jwt.encode({"role": role, "sub": sub}, "test-secret", algorithm="HS256")}


@pytest.fixture
def client(monkeypatch):
    db = pathlib.Path(tempfile.mkdtemp()) / "academic.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db}")
    from academic_app.main import app
    with TestClient(app) as test_client:
        service = {"X-API-Key": "test-service-key"}
        test_client.post("/courses", json={"courseId": "IT101", "courseName": "A", "credits": 3, "courseType": "THEORY",
                                           "capacity": 10, "scheduleSlot": "T2-S1"}, headers=service)
        test_client.post("/students/bulk", json=[{"studentId": "SV001", "fullName": "A", "email": "a@b.c"},
                                                 {"studentId": "SV002", "fullName": "B", "email": "b@b.c"}],
                         headers=service)
        yield test_client


def body(student="SV001", courses=("IT101",)):
    return {"studentId": student, "semester": "2026-1", "courseIds": list(courses)}


def test_không_xác_thực_bị_từ_chối(client):
    assert client.post("/registrations", json=body()).status_code == 401
    assert client.post("/registrations", json=body(), headers={"X-API-Key": "sai"}).status_code == 401
    assert client.post("/registrations", json=body(), headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_sai_vai_trò_bị_từ_chối(client):
    assert client.post("/registrations", json=body(), headers=token("FINANCE_STAFF", "x")).status_code == 403
    assert client.post("/courses", json={}, headers=token("STUDENT", "SV001")).status_code == 403


def test_sinh_viên_chỉ_thao_tác_dữ_liệu_của_mình(client):
    assert client.post("/registrations", json=body("SV002"), headers=token("STUDENT", "SV001")).status_code == 403


def test_đăng_ký_trả_transactionId_trong_header_và_body(client):
    response = client.post("/registrations", json=body(), headers=token("STUDENT", "SV001"))
    assert response.status_code == 201
    assert response.headers["X-Transaction-Id"] == response.json()["transactionId"]
    assert response.json()["courses"] == [{"courseId": "IT101", "credits": 3, "type": "THEORY"}]


def test_đăng_ký_trùng_và_học_phần_không_tồn_tại_bị_từ_chối(client):
    headers = token("STUDENT", "SV001")
    assert client.post("/registrations", json=body(), headers=headers).status_code == 201
    again = client.post("/registrations", json=body(), headers=headers)
    assert again.status_code == 409 and again.json()["detail"]["reasons"] == ["ALREADY_REGISTERED:IT101"]
    assert client.post("/registrations", json=body(courses=("IT999",)), headers=headers).status_code == 409


def test_định_dạng_sai_trả_422(client):
    headers = token("STUDENT", "SV001")
    assert client.post("/registrations", json={"studentId": "XX", "semester": "2026-1", "courseIds": ["IT101"]},
                       headers=headers).status_code == 422
    assert client.post("/registrations", json={"studentId": "SV001", "semester": "2026-9", "courseIds": ["IT101"]},
                       headers=headers).status_code == 422


def test_xuất_liên_hệ_theo_lô_cho_dịch_vụ(client):
    response = client.get("/contacts/export", headers={"X-API-Key": "test-service-key"})
    assert [r["studentId"] for r in response.json()] == ["SV001", "SV002"]
    assert client.get("/contacts/export", headers=token("STUDENT", "SV001")).status_code == 403
