"""Web Portal UI và Reverse Proxy tới 4 microservice (Academic, Finance, Notification, Integration)."""
import asyncio
import os
import pathlib
import time

import httpx
import jwt
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

STATIC_DIR = pathlib.Path(__file__).resolve().parent / "static"

SERVICE_URLS = {
    "academic": os.environ.get("ACADEMIC_URL", "http://academic-api:8001"),
    "finance": os.environ.get("FINANCE_URL", "http://finance-svc:8002"),
    "notification": os.environ.get("NOTIFICATION_URL", "http://notification-svc:8003"),
    "integration": os.environ.get("INTEGRATION_URL", "http://integration-svc:8004"),
}
MAILPIT_URL = os.environ.get("MAILPIT_URL", "http://mailpit:8025")
RABBITMQ_API_URL = os.environ.get("RABBITMQ_API_URL", "http://rabbitmq:15672/api")
RABBITMQ_AUTH = (os.environ.get("RABBITMQ_ADMIN_USER", "admin"), os.environ.get("RABBITMQ_ADMIN_PASSWORD", ""))
ROLES = {"STUDENT", "ACADEMIC_STAFF", "FINANCE_STAFF", "INTEGRATION_ADMIN"}

app = FastAPI(title="THHT Web Portal", version="1.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class TokenRequest(BaseModel):
    role: str
    sub: str


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/auth/token")
async def issue_demo_token(body: TokenRequest) -> dict:
    if body.role not in ROLES or not body.sub.strip():
        raise HTTPException(400, "INVALID_ROLE_OR_SUB")
    secret = os.environ.get("JWT_SECRET", "")
    if not secret:
        raise HTTPException(500, "JWT_SECRET_NOT_CONFIGURED")
    now = int(time.time())
    token = jwt.encode(
        {"sub": body.sub.strip(), "role": body.role, "iat": now, "exp": now + 8 * 3600},
        secret,
        algorithm="HS256",
    )
    return {"token": token, "role": body.role, "sub": body.sub.strip()}


@app.get("/api/system/health")
async def system_health() -> dict:
    async def check(client: httpx.AsyncClient, name: str, base_url: str) -> tuple[str, bool]:
        try:
            r = await client.get(f"{base_url}/health", timeout=2.0)
            return name, r.status_code == 200
        except httpx.HTTPError:
            return name, False

    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(*(check(client, k, v) for k, v in SERVICE_URLS.items()))
    return dict(results)


@app.get("/api/infra/mailpit/messages")
async def mailpit_messages(limit: int = 50, query: str = "") -> Response:
    url = f"{MAILPIT_URL}/api/v1/search" if query else f"{MAILPIT_URL}/api/v1/messages"
    params = {"limit": limit, **({"query": query} if query else {})}
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(url, params=params, timeout=5.0)
            return Response(content=r.content, status_code=r.status_code, media_type="application/json")
        except httpx.HTTPError as exc:
            raise HTTPException(502, "MAILPIT_UNAVAILABLE") from exc


@app.get("/api/infra/mailpit/message/{msg_id}")
async def mailpit_message_detail(msg_id: str) -> Response:
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(f"{MAILPIT_URL}/api/v1/message/{msg_id}", timeout=5.0)
            return Response(content=r.content, status_code=r.status_code, media_type="application/json")
        except httpx.HTTPError as exc:
            raise HTTPException(502, "MAILPIT_UNAVAILABLE") from exc


@app.get("/api/infra/rabbitmq/{resource}")
async def rabbitmq_proxy(resource: str) -> Response:
    if resource not in {"overview", "queues", "exchanges", "connections", "consumers"}:
        raise HTTPException(404, "UNKNOWN_RABBITMQ_RESOURCE")
    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(f"{RABBITMQ_API_URL}/{resource}", auth=RABBITMQ_AUTH, timeout=5.0)
            return Response(content=r.content, status_code=r.status_code, media_type="application/json")
        except httpx.HTTPError as exc:
            raise HTTPException(502, "RABBITMQ_UNAVAILABLE") from exc


@app.api_route("/api/{service}/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(service: str, path: str, request: Request) -> Response:
    base_url = SERVICE_URLS.get(service)
    if not base_url:
        raise HTTPException(404, "UNKNOWN_SERVICE")
    target = f"{base_url}/{path}"
    if request.url.query:
        target = f"{target}?{request.url.query}"
    headers = {}
    for h in ("authorization", "content-type", "x-transaction-id"):
        if h in request.headers:
            headers[h] = request.headers[h]
    body = await request.body()
    async with httpx.AsyncClient() as client:
        try:
            upstream = await client.request(
                request.method,
                target,
                content=body if body else None,
                headers=headers,
                timeout=10.0,
            )
        except httpx.HTTPError as exc:
            raise HTTPException(502, f"UPSTREAM_UNAVAILABLE: {service}") from exc
    resp_headers = {}
    if "x-transaction-id" in upstream.headers:
        resp_headers["X-Transaction-Id"] = upstream.headers["x-transaction-id"]
    if "content-type" in upstream.headers:
        resp_headers["Content-Type"] = upstream.headers["content-type"]
    return Response(content=upstream.content, status_code=upstream.status_code, headers=resp_headers)
