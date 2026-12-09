"""
backend/app/database.py

Database configuration for SQLAlchemy and Alembic.
Loads environment variables, creates the engine, session factory,
and provides Base metadata for migration autogeneration.
"""
import logging
from urllib.parse import parse_qs, urlparse
from fastapi import FastAPI
from sqlalchemy import create_engine, text, event
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import NullPool
from app.core.config import settings

logger = logging.getLogger(__name__)

# Read database URL from validated settings
DATABASE_URL = settings.DATABASE_URL

_parsed_db_url = urlparse(DATABASE_URL)
_db_host = (_parsed_db_url.hostname or "").lower()
_db_query = parse_qs(_parsed_db_url.query)

# Only disable SQLAlchemy pooling when explicitly requested (e.g., serverless functions).
# For long-lived FastAPI/Gunicorn workers talking to pooled.db.prisma.io, keeping a small
# QueuePool reuses warm TLS connections while still disabling psycopg prepared statements
# for PgBouncer transaction mode.
_use_null_pool = settings.DATABASE_USE_NULL_POOL
_is_transaction_pooler = _use_null_pool or (_db_host == "pooled.db.prisma.io")

_connect_args: dict = {}
if DATABASE_URL.startswith("postgresql"):
    _connect_args["connect_timeout"] = 10
    if settings.DATABASE_SSL_MODE:
        _connect_args["sslmode"] = settings.DATABASE_SSL_MODE
    elif (_db_host == "db.prisma.io" or _db_host.endswith(".db.prisma.io")) and "sslmode" not in _db_query:
        _connect_args["sslmode"] = "require"
    if _is_transaction_pooler:
        _connect_args["prepare_threshold"] = None

_engine_kwargs: dict = {
    "pool_pre_ping": True,
}
if _connect_args:
    _engine_kwargs["connect_args"] = _connect_args

if _use_null_pool:
    _engine_kwargs["poolclass"] = NullPool
else:
    _engine_kwargs.update(
        {
            "pool_size": settings.DATABASE_POOL_SIZE,
            "max_overflow": settings.DATABASE_MAX_OVERFLOW,
            "pool_timeout": settings.DATABASE_POOL_TIMEOUT,
            "pool_recycle": settings.DATABASE_POOL_RECYCLE,
        }
    )

# Create SQLAlchemy engine with connection health pre-ping and parameterized pooling
engine = create_engine(DATABASE_URL, **_engine_kwargs)


@event.listens_for(engine, "checkout")
def receive_pool_checkout(dbapi_conn, connection_record, connection_proxy):
    if not hasattr(engine.pool, "size"):
        return
    max_overflow = getattr(engine.pool, "_max_overflow", 0)
    total_capacity = engine.pool.size() + max_overflow
    checked_out = engine.pool.checkedout()
    if total_capacity > 0 and (checked_out / total_capacity) >= 0.8:
        logger.warning(
            "DB Connection Pool Capacity Warning: %d/%d connections checked out (>80%% pool utilization).",
            checked_out, total_capacity
        )

# Session factory — creates new DB sessions per request
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for all ORM models
Base = declarative_base()


def get_db():
    """Provide a database session for route handlers.

    Yields a session that is automatically closed after the request completes.
    FastAPI injects this into any route that declares it as a dependency.
    """
    database = SessionLocal()
    try:
        yield database
    finally:
        database.close()

