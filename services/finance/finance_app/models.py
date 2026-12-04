"""Mô hình dữ liệu Finance theo ERD Bước 2."""
import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def uid() -> str:
    return str(uuid.uuid4())


class TuitionRate(Base):
    __tablename__ = "tuition_rate"
    __table_args__ = (UniqueConstraint("semester", "courseType"),)
    tuitionRateId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    semester: Mapped[str] = mapped_column(String(8))
    courseType: Mapped[str] = mapped_column(String(10))
    unitPrice: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="VND")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Receivable(Base):
    __tablename__ = "receivable"
    __table_args__ = (UniqueConstraint("studentId", "semester"),)  # DR-03
    receivableId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    studentId: Mapped[str] = mapped_column(String(10))
    semester: Mapped[str] = mapped_column(String(8))
    totalAmount: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="VND")
    status: Mapped[str] = mapped_column(String(10))
    dueDate: Mapped[date] = mapped_column(Date)
    needsManualReview: Mapped[bool] = mapped_column(Boolean, default=False)
    manualReviewReason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    lastEventAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ReceivableItem(Base):
    __tablename__ = "receivable_item"
    __table_args__ = (UniqueConstraint("receivableId", "courseId"),)
    receivableItemId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    receivableId: Mapped[str] = mapped_column(ForeignKey("receivable.receivableId"))
    tuitionRateId: Mapped[str | None] = mapped_column(String(36), nullable=True)
    courseId: Mapped[str] = mapped_column(String(10))
    credits: Mapped[int] = mapped_column(Integer)
    courseType: Mapped[str] = mapped_column(String(10))
    unitPrice: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(Integer)


class ProcessedEvent(Base):
    __tablename__ = "processed_event"
    consumerName: Mapped[str] = mapped_column(String(20), primary_key=True)
    eventId: Mapped[str] = mapped_column(String(60), primary_key=True)
    transactionId: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(20))
    resultPublished: Mapped[bool] = mapped_column(Boolean, default=False)
    processedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
