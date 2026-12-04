"""Mô hình dữ liệu Notification theo ERD Bước 2."""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def uid() -> str:
    return str(uuid.uuid4())


class Template(Base):
    __tablename__ = "template"
    templateId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    templateCode: Mapped[str] = mapped_column(String(40), unique=True)
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class RecipientContact(Base):
    __tablename__ = "recipient_contact"
    contactId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    studentId: Mapped[str] = mapped_column(String(10), unique=True)
    fullName: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    updatedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Notification(Base):
    __tablename__ = "notification"
    notificationId: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    transactionId: Mapped[str] = mapped_column(String(40), index=True)
    sourceEventId: Mapped[str] = mapped_column(String(60), unique=True)
    studentId: Mapped[str] = mapped_column(String(10), index=True)
    semester: Mapped[str] = mapped_column(String(8))
    templateId: Mapped[str | None] = mapped_column(String(36), nullable=True)
    contactId: Mapped[str | None] = mapped_column(String(36), nullable=True)
    channel: Mapped[str] = mapped_column(String(20))
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(8))
    failureReason: Mapped[str | None] = mapped_column(String(60), nullable=True)
    amountUpdatedAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attemptCount: Mapped[int] = mapped_column(Integer, default=0)
    createdAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sentAt: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProcessedEvent(Base):
    __tablename__ = "processed_event"
    consumerName: Mapped[str] = mapped_column(String(20), primary_key=True)
    eventId: Mapped[str] = mapped_column(String(60), primary_key=True)
    transactionId: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(20))
    resultPublished: Mapped[bool] = mapped_column(Boolean, default=False)
    processedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
