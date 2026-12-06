"""Finance System: consumer tạo khoản thu và API cấu hình đơn giá, giả lập thanh toán, xem khoản thu (IF-05, IF-06, IF-12)."""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from common.amqp import Consumer, Publisher, connect
from common.db import create_tables, make_engine, make_session_factory
from common.envelope import now_utc
from common.lifecycle import stop_all
from common.logging import configure, get_logger
from common.security import Principal, require
from finance_app.consumer import FinanceHandler
from finance_app.models import Base, Receivable, ReceivableItem, TuitionRate

log = get_logger("finance")
state: dict = {}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure()
    engine = make_engine()
    await create_tables(engine, Base)
    sf = make_session_factory(engine)
    publisher = Publisher()
    await publisher.start()
    handler = FinanceHandler(sf, publisher)
    connection = await connect()
    channel = await connection.channel()
    consumer = Consumer(channel, "finance.registration.in", handler.handle, on_retry=handler.on_retry,
                        on_dlq=handler.on_dlq)
    await consumer.start()
    state["session_factory"] = sf
    log.info("finance_started")
    yield
    await stop_all([consumer], publisher)
    await connection.close()
    await engine.dispose()


app = FastAPI(title="Finance System", version="1.0", lifespan=lifespan)


class RateIn(BaseModel):
    semester: str = Field(pattern=r"^[0-9]{4}-[123]$")
    courseType: str = Field(pattern="^(THEORY|PRACTICE)$")
    unitPrice: int = Field(gt=0)
    active: bool = True


def _view(r: Receivable, items: list[ReceivableItem]) -> dict:
    return {"receivableId": r.receivableId, "studentId": r.studentId, "semester": r.semester,
            "totalAmount": r.totalAmount, "currency": r.currency, "status": r.status,
            "dueDate": r.dueDate.isoformat(), "needsManualReview": r.needsManualReview,
            "manualReviewReason": r.manualReviewReason,
            "items": [{"courseId": i.courseId, "credits": i.credits, "courseType": i.courseType,
                       "unitPrice": i.unitPrice, "amount": i.amount} for i in sorted(items, key=lambda x: x.courseId)]}


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/rates", status_code=201)
async def upsert_rate(body: RateIn, _p: Principal = Depends(require("FINANCE_STAFF"))) -> dict:
    async with state["session_factory"]() as session, session.begin():
        rate = (await session.execute(select(TuitionRate).where(
            TuitionRate.semester == body.semester, TuitionRate.courseType == body.courseType))).scalar_one_or_none()
        if rate is None:
            rate = TuitionRate(semester=body.semester, courseType=body.courseType, currency="VND")
            session.add(rate)
        rate.unitPrice, rate.active = body.unitPrice, body.active
    return {"semester": body.semester, "courseType": body.courseType, "unitPrice": body.unitPrice,
            "active": body.active}


@app.get("/rates")
async def list_rates(_p: Principal = Depends(require("FINANCE_STAFF"))) -> list[dict]:
    async with state["session_factory"]() as session:
        rows = (await session.execute(select(TuitionRate).order_by(TuitionRate.semester,
                                                                   TuitionRate.courseType))).scalars().all()
    return [{"semester": r.semester, "courseType": r.courseType, "unitPrice": r.unitPrice, "active": r.active}
            for r in rows]


@app.get("/receivables")
async def get_receivables(studentId: str | None = None, semester: str | None = None,
                          principal: Principal = Depends(require("FINANCE_STAFF", "STUDENT"))) -> list[dict]:
    if principal.role == "STUDENT":
        if not studentId or principal.sub != studentId:  # SR-02
            raise HTTPException(403, "FORBIDDEN")
    query = select(Receivable)
    if studentId:
        query = query.where(Receivable.studentId == studentId)
    if semester:
        query = query.where(Receivable.semester == semester)
    query = query.order_by(Receivable.updatedAt.desc())
    async with state["session_factory"]() as session:
        rows = (await session.execute(query)).scalars().all()
        out = []
        for r in rows:
            items = (await session.execute(select(ReceivableItem).where(
                ReceivableItem.receivableId == r.receivableId))).scalars().all()
            out.append(_view(r, list(items)))
    return out


@app.post("/receivables/{student_id}/{semester}/pay")
async def simulate_payment(student_id: str, semester: str,
                           _p: Principal = Depends(require("FINANCE_STAFF"))) -> dict:
    """Giả lập thanh toán: UNPAID → PAID (ngoài phạm vi thanh toán thật)."""
    async with state["session_factory"]() as session, session.begin():
        r = (await session.execute(select(Receivable).where(
            Receivable.studentId == student_id, Receivable.semester == semester).with_for_update())).scalar_one_or_none()
        if r is None:
            raise HTTPException(404, "RECEIVABLE_NOT_FOUND")
        if r.status != "UNPAID":
            raise HTTPException(409, "NOT_UNPAID")
        r.status, r.updatedAt = "PAID", now_utc()
    return {"studentId": student_id, "semester": semester, "status": "PAID"}
