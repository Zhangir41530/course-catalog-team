"""Database engine, session factory and the SQL query counter (X-SQL-Queries)."""

from collections.abc import AsyncIterator
from contextvars import ContextVar

from sqlalchemy import MetaData, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings

# Constraint names are predictable, so a migration and an error handler can
# refer to them (for example courses_pkey or enrollments_course_id_fkey).
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


engine = create_async_engine(settings.database_url, pool_pre_ping=True, pool_size=5)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class QueryCounter:
    def __init__(self) -> None:
        self.count = 0


# One counter object per HTTP request; the middleware puts it here.
query_counter: ContextVar[QueryCounter | None] = ContextVar("query_counter", default=None)


@event.listens_for(engine.sync_engine, "before_cursor_execute")
def _count_query(conn, cursor, statement, parameters, context, executemany):
    counter = query_counter.get()
    if counter is not None:
        counter.count += 1


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
