"""TransactionLog (append-only) của Integration Layer."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Index
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TransactionLog(Base):
    __tablename__ = "transaction_log"
    __table_args__ = (Index("ix_log_tx_time", "transactionId", "loggedAt"),)
    logId: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    transactionId: Mapped[str] = mapped_column(String(40))
    eventId: Mapped[str] = mapped_column(String(60))
    type: Mapped[str] = mapped_column(String(40))
    sourceSystem: Mapped[str] = mapped_column(String(20))
    step: Mapped[str] = mapped_column(String(30))
    result: Mapped[str] = mapped_column(String(10))
    errorCategory: Mapped[str | None] = mapped_column(String(10), nullable=True)
    errorCode: Mapped[str | None] = mapped_column(String(40), nullable=True)
    message: Mapped[str | None] = mapped_column(String(200), nullable=True)
    attemptCount: Mapped[int] = mapped_column(Integer, default=0)
    loggedAt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
