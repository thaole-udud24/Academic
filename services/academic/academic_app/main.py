"""Academic System: API đăng ký, hủy, cấu hình học phần, xuất liên hệ (IF-01, IF-13)."""
import re
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from common.db import create_tables, make_engine, make_session_factory
from common.logging import configure, get_logger
from common.security import Principal, require
from academic_app import registration_service as service
from academic_app.models import (Base, CompletedCourse, Course, CoursePrerequisite, Registration,
                                 RegistrationItem, Student)

log = get_logger("academic")
state: dict = {}
STUDENT_RE = re.compile(r"^SV[0-9]{3,8}$")
SEMESTER_RE = re.compile(r"^[0-9]{4}-[123]$")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure()
    engine = make_engine()
    await create_tables(engine, Base)
    state["session_factory"] = make_session_factory(engine)
    yield
    await engine.dispose()


app = FastAPI(title="Academic System", version="1.0", lifespan=lifespan)


class RegistrationRequest(BaseModel):
    studentId: str
    semester: str
    courseIds: list[str] = Field(min_length=1)


class CourseIn(BaseModel):
    courseId: str
    courseName: str
    credits: int = Field(gt=0)
    courseType: str = Field(pattern="^(THEORY|PRACTICE)$")
    capacity: int = Field(gt=0)
    scheduleSlot: str
    prerequisites: list[str] = []


class StudentIn(BaseModel):
    studentId: str
    fullName: str
    email: str | None = None
    phone: str | None = None
    completedCourses: list[str] = []


def _check(request: RegistrationRequest, principal: Principal) -> None:
    if not STUDENT_RE.match(request.studentId) or not SEMESTER_RE.match(request.semester):
        raise HTTPException(422, "INVALID_FORMAT")
    if principal.role == "STUDENT" and principal.sub != request.studentId:  # SR-02: chỉ dữ liệu của mình
        raise HTTPException(403, "FORBIDDEN")


async def _run(operation, request: RegistrationRequest, response: Response) -> dict:
    for attempt in range(3):  # đăng ký đầu tiên song song cùng sinh viên có thể đụng unique
        try:
            async with state["session_factory"]() as session, session.begin():
                result = await operation(session, request.studentId, request.semester, request.courseIds)
            response.headers["X-Transaction-Id"] = result["transactionId"]
            return result
        except service.RejectedError as error:
            raise HTTPException(409, {"code": "REJECTED", "reasons": error.reasons}) from error
        except IntegrityError:
            if attempt == 2:
                raise
    raise HTTPException(500, "UNREACHABLE")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/registrations", status_code=201)
async def register(request: RegistrationRequest, response: Response,
                   principal: Principal = Depends(require("STUDENT"))) -> dict:
    _check(request, principal)
    return await _run(service.register, request, response)


@app.post("/registrations/cancel")
async def cancel(request: RegistrationRequest, response: Response,
                 principal: Principal = Depends(require("STUDENT"))) -> dict:
    _check(request, principal)
    return await _run(service.cancel, request, response)


@app.post("/courses", status_code=201)
async def upsert_course(body: CourseIn, _p: Principal = Depends(require("ACADEMIC_STAFF"))) -> dict:
    async with state["session_factory"]() as session, session.begin():
        course = await session.get(Course, body.courseId)
        if course is None:
            course = Course(courseId=body.courseId, seatsTaken=0)
            session.add(course)
        course.courseName, course.credits, course.courseType = body.courseName, body.credits, body.courseType
        course.capacity, course.scheduleSlot = body.capacity, body.scheduleSlot
        await session.flush()
        existing = set((await session.execute(select(CoursePrerequisite.prerequisiteCourseId).where(
            CoursePrerequisite.courseId == body.courseId))).scalars().all())
        for prerequisite in set(body.prerequisites) - existing:
            session.add(CoursePrerequisite(courseId=body.courseId, prerequisiteCourseId=prerequisite))
    return {"courseId": body.courseId}


@app.post("/students/bulk", status_code=201)
async def upsert_students(body: list[StudentIn], _p: Principal = Depends(require("ACADEMIC_STAFF"))) -> dict:
    async with state["session_factory"]() as session, session.begin():
        for item in body:
            student = await session.get(Student, item.studentId)
            if student is None:
                student = Student(studentId=item.studentId)
                session.add(student)
            student.fullName, student.email, student.phone = item.fullName, item.email, item.phone
        await session.flush()
        for item in body:
            have = set((await session.execute(select(CompletedCourse.courseId).where(
                CompletedCourse.studentId == item.studentId))).scalars().all())
            for course_id in set(item.completedCourses) - have:
                session.add(CompletedCourse(studentId=item.studentId, courseId=course_id))
    return {"count": len(body)}


@app.get("/courses")
async def list_courses(_p: Principal = Depends(require("STUDENT", "ACADEMIC_STAFF", "FINANCE_STAFF", "INTEGRATION_ADMIN"))) -> list[dict]:
    async with state["session_factory"]() as session:
        courses = (await session.execute(select(Course).order_by(Course.courseId))).scalars().all()
        prereqs = (await session.execute(select(CoursePrerequisite))).scalars().all()
    prereq_map: dict[str, list[str]] = {}
    for p in prereqs:
        prereq_map.setdefault(p.courseId, []).append(p.prerequisiteCourseId)
    return [{"courseId": c.courseId, "courseName": c.courseName, "credits": c.credits,
             "courseType": c.courseType, "capacity": c.capacity, "seatsTaken": c.seatsTaken,
             "scheduleSlot": c.scheduleSlot, "prerequisites": sorted(prereq_map.get(c.courseId, []))}
            for c in courses]


@app.get("/registrations")
async def get_registrations(studentId: str, semester: str | None = None,
                            principal: Principal = Depends(require("STUDENT", "ACADEMIC_STAFF", "INTEGRATION_ADMIN"))) -> list[dict]:
    if principal.role == "STUDENT" and principal.sub != studentId:
        raise HTTPException(403, "FORBIDDEN")
    query = select(Registration).where(Registration.studentId == studentId)
    if semester:
        query = query.where(Registration.semester == semester)
    async with state["session_factory"]() as session:
        regs = (await session.execute(query.order_by(Registration.semester))).scalars().all()
        out = []
        for reg in regs:
            items = (await session.execute(select(RegistrationItem).where(
                RegistrationItem.registrationId == reg.registrationId).order_by(RegistrationItem.courseId))).scalars().all()
            out.append({
                "registrationId": reg.registrationId,
                "studentId": reg.studentId,
                "semester": reg.semester,
                "status": reg.status,
                "items": [{"courseId": i.courseId, "credits": i.credits, "courseType": i.courseType,
                           "status": i.status} for i in items],
            })
    return out


@app.get("/students/{student_id}")
async def get_student(student_id: str,
                      principal: Principal = Depends(require("STUDENT", "ACADEMIC_STAFF", "INTEGRATION_ADMIN"))) -> dict:
    if principal.role == "STUDENT" and principal.sub != student_id:
        raise HTTPException(403, "FORBIDDEN")
    async with state["session_factory"]() as session:
        student = await session.get(Student, student_id)
        if student is None:
            raise HTTPException(404, "STUDENT_NOT_FOUND")
        completed = (await session.execute(select(CompletedCourse.courseId).where(
            CompletedCourse.studentId == student_id))).scalars().all()
    return {"studentId": student.studentId, "fullName": student.fullName,
            "completedCourses": sorted(completed)}


@app.get("/contacts/export")
async def export_contacts(_p: Principal = Depends(require("ACADEMIC_STAFF"))) -> list[dict]:
    """IF-13: xuất liên hệ theo lô để Notification nạp (BL-12)."""
    async with state["session_factory"]() as session:
        rows = (await session.execute(select(Student).order_by(Student.studentId))).scalars().all()
    return [{"studentId": s.studentId, "fullName": s.fullName, "email": s.email, "phone": s.phone} for s in rows]
