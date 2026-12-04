"""Mô hình dữ liệu Academic theo ERD Bước 2 (seatsTaken bổ sung để giữ chỗ nguyên tử)."""
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def uid() -> str:
    return str(uuid.uuid4())


class Student(Base):
    __tablename__ = "student"
    studentId: Mapped[str] = mapped_column(String(10), primary_key=True)
    fullName: Mapped[str] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)


class Course(Base):
    __tablename__ = "course"
    courseId: Mapped[str] = mapped_column(String(10), primary_key=True)
    courseName: Mapped[str] = mapped_column(String(160))
    credits: Mapped[int] = mapped_column(Integer)
    courseType: Mapped[str] = mapped_column(String(10))
    capacity: Mapped[int] = mapped_column(Integer)
    seatsTaken: Mapped[int] = mapped_column(Integer, default=0)
    scheduleSlot: Mapped[str] = mapped_column(String(20))


class CoursePrerequisite(Base):
    __tablename__ = "course_prerequisite"
    courseId: Mapped[str] = mapped_column(ForeignKey("course.courseId"), primary_key=True)
    prerequisiteCourseId: Mapped[str] = mapped_column(ForeignKey("course.courseId"), primary_key=True)


class CompletedCourse(Base):
    __tablename__ = "completed_course"
    studentId: Mapped[str] = mapped_column(ForeignKey("student.studentId"), primary_key=True)
    courseId: Mapped[str] = mapped_column(ForeignKey("course.courseId"), primary_key=True)


class Registration(Base):
    __tablename__ = "registration"
    __table_args__ = (UniqueConstraint("studentId", "semester"),)
    registrationId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    studentId: Mapped[str] = mapped_column(ForeignKey("student.studentId"))
    semester: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(12))
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RegistrationItem(Base):
    __tablename__ = "registration_item"
    __table_args__ = (UniqueConstraint("registrationId", "courseId"),)
    registrationItemId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    registrationId: Mapped[str] = mapped_column(ForeignKey("registration.registrationId"))
    courseId: Mapped[str] = mapped_column(ForeignKey("course.courseId"))
    credits: Mapped[int] = mapped_column(Integer)
    courseType: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12))
    registeredAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cancelledAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Outbox(Base):
    __tablename__ = "outbox"
    eventId: Mapped[str] = mapped_column(String(40), primary_key=True)
    transactionId: Mapped[str] = mapped_column(String(40), index=True)
    type: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(8))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    payload: Mapped[dict] = mapped_column(JSON)
    publishStatus: Mapped[str] = mapped_column(String(10), default="PENDING", index=True)
    publishedAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attemptCount: Mapped[int] = mapped_column(Integer, default=0)
