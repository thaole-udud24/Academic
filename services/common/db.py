"""Engine và session bất đồng bộ; khởi tạo lược đồ khi dịch vụ khởi động."""
import asyncio
import os

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine


def make_engine(url: str | None = None) -> AsyncEngine:
    url = url or os.environ["DATABASE_URL"]
    if url.startswith("postgresql"):
        timeout = os.environ.get("DB_STATEMENT_TIMEOUT_MS", "2000")
        return create_async_engine(url, pool_size=10, max_overflow=20, pool_pre_ping=True,
                                   connect_args={"options": f"-c statement_timeout={timeout}"})
    return create_async_engine(url)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)


async def create_tables(engine: AsyncEngine, base, attempts: int = 30) -> None:
    for attempt in range(attempts):
        try:
            async with engine.begin() as connection:
                await connection.run_sync(base.metadata.create_all)
            return
        except Exception:
            if attempt == attempts - 1:
                raise
            await asyncio.sleep(1)
