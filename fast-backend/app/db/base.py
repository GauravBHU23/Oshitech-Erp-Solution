"""Async SQLAlchemy engine/session — points at the SAME Postgres database the Django
backend uses (see migration plan: shared schema, no separate DB, no data migration)."""
import re
from collections.abc import AsyncGenerator
from uuid import uuid4
from urllib.parse import quote

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.config import get_settings


class Base(DeclarativeBase):
    pass


# Matches scheme://user:password@host[:port]/db, taking the password greedily up to
# the LAST @ before the host — a literal @ in the password (seen in this project's real
# DATABASE_URL) otherwise gets mis-parsed as part of the host by a naive first-@ split.
_DSN_RE = re.compile(r"^(?P<scheme>postgres(?:ql)?(?:\+\w+)?://)(?P<user>[^:/]+):(?P<password>.*)@(?P<host>[^:@/]+)(?P<port>:\d+)?/(?P<db>.+)$")


def _async_url(database_url: str) -> str:
    """Rewrite Django's sync DATABASE_URL (postgres:// or postgresql://) to the asyncpg
    driver, and percent-encode the password so SQLAlchemy's URL parser never has to
    guess where the password ends and the host begins."""
    match = _DSN_RE.match(database_url)
    if not match:
        return database_url
    parts = match.groupdict()
    encoded_password = quote(parts["password"], safe="")
    return f"postgresql+asyncpg://{parts['user']}:{encoded_password}@{parts['host']}{parts['port'] or ''}/{parts['db']}"


settings = get_settings()
_engine_url = _async_url(settings.database_url)
_engine_url += "&" if "?" in _engine_url else "?"
_engine_url += "prepared_statement_cache_size=0"
engine = create_async_engine(
    _engine_url,
    poolclass=NullPool,  # PgBouncer owns the pool; don't keep asyncpg clients pinned.
    pool_pre_ping=True,
    connect_args={"prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__"},
)
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session
