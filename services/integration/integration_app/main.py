"""Integration Layer: consumer kiểm tra, biến đổi, chuyển tiếp, ghi nhật ký; API tra cứu và DLQ (IF-03…IF-11, IF-15)."""
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from common.amqp import Consumer, Publisher, connect
from common.db import create_tables, make_engine, make_session_factory
from common.lifecycle import stop_all
from common.logging import configure, get_logger
from common.security import require
from integration_app import dlq, logstore
from integration_app.consumers import Handlers
from integration_app.models import Base

log = get_logger("integration")
state: dict = {}

PAGE = """<!doctype html><meta charset="utf-8"><title>Tra cứu giao dịch</title>
<h2>Tra cứu giao dịch (FR-05)</h2>
<p><input id="tok" size="60" placeholder="JWT vai trò INTEGRATION_ADMIN"> <input id="tx" size="30" placeholder="transactionId">
<button onclick="go()">Tra cứu</button></p><pre id="out"></pre>
<script>async function go(){const r=await fetch('/transactions/'+encodeURIComponent(document.getElementById('tx').value),
{headers:{Authorization:'Bearer '+document.getElementById('tok').value}});
document.getElementById('out').textContent=JSON.stringify(await r.json(),null,2);}</script>"""


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure()
    engine = make_engine()
    await create_tables(engine, Base)
    sf = make_session_factory(engine)
    publisher = Publisher()
    await publisher.start()
    handlers = Handlers(sf, publisher)
    connection = await connect()
    channel = await connection.channel()
    consumers = [
        Consumer(channel, "il.registration.in", handlers.registration, on_retry=handlers.on_retry, on_dlq=handlers.on_dlq),
        Consumer(channel, "il.receivable.in", handlers.receivable, on_retry=handlers.on_retry, on_dlq=handlers.on_dlq),
        Consumer(channel, "il.notification.result.in", handlers.notification_result, on_retry=handlers.on_retry,
                 on_dlq=handlers.on_dlq),
        Consumer(channel, "il.log.in", handlers.step_logged, retry=False),
    ]
    for consumer in consumers:
        await consumer.start()
    state.update(session_factory=sf, channel=channel, handlers=handlers)
    log.info("integration_started")
    yield
    await stop_all(consumers, publisher)
    await connection.close()
    await engine.dispose()


app = FastAPI(title="Integration Layer", version="1.0", lifespan=lifespan)


class ReplayRequest(BaseModel):
    queue: str
    count: int = 1


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def page() -> str:
    return PAGE


@app.get("/transactions")
async def list_transactions(limit: int = 50, _p=Depends(require("INTEGRATION_ADMIN"))) -> list[dict]:
    return await logstore.list_transactions(state["session_factory"], min(max(limit, 1), 200))


@app.get("/transactions/{transaction_id}")
async def transaction(transaction_id: str, _p=Depends(require("INTEGRATION_ADMIN"))) -> dict:
    view = await logstore.transaction_view(state["session_factory"], transaction_id)
    if view is None:
        raise HTTPException(404, "TRANSACTION_NOT_FOUND")
    return view


@app.get("/alerts")
async def alerts(_p=Depends(require("INTEGRATION_ADMIN"))) -> dict:
    return await logstore.alerts(state["session_factory"], int(os.environ.get("ALERT_FAIL_THRESHOLD", "5")),
                                 int(os.environ.get("ALERT_WINDOW_S", "300")),
                                 int(os.environ.get("ALERT_DISPLAY_S", "60")))


@app.get("/dlq")
async def dlq_summary(_p=Depends(require("INTEGRATION_ADMIN"))) -> list[dict]:
    return await dlq.summary(state["channel"])


@app.get("/dlq/{queue}")
async def dlq_peek(queue: str, limit: int = 20, _p=Depends(require("INTEGRATION_ADMIN"))) -> list[dict]:
    if queue not in dlq.DLQ_QUEUES:
        raise HTTPException(404, "UNKNOWN_DLQ")
    return await dlq.peek(state["channel"], queue, limit)


@app.post("/dlq/replay")
async def dlq_replay(body: ReplayRequest, _p=Depends(require("INTEGRATION_ADMIN"))) -> dict:
    async def on_replayed(envelope: dict) -> None:
        await state["handlers"]._log(envelope, "REPLAYED")
    try:
        count = await dlq.replay(state["channel"], body.queue, body.count, on_replayed)
    except ValueError as error:
        raise HTTPException(404, "UNKNOWN_DLQ") from error
    return {"replayed": count}
