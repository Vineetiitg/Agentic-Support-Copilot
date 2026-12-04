from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.config import settings
from app.core.logging import logger


class Base(DeclarativeBase):
    pass


class UserRecord(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="user", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ChatSessionRecord(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    last_preview: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class ChatMessageRecord(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources_json: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    route: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class MessageFeedbackRecord(Base):
    __tablename__ = "message_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    session_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_positive: Mapped[bool] = mapped_column(Boolean, nullable=False)
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class DocumentRecordDB(Base):
    __tablename__ = "documents"

    doc_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    source_path: Mapped[str] = mapped_column(String(512), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ingested_at: Mapped[str] = mapped_column(String(64), nullable=False)


class EvalRunRecord(Base):
    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    questions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_hit_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    faithfulness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    context_recall: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    answer_relevancy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    answer_correctness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    context_precision: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ood_interception_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    report_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None
_cached_db_url: Optional[str] = None
_initialized_urls: set[str] = set()


def _prepare_sqlite_dir(db_url: str) -> None:
    if db_url.startswith("sqlite") and ":memory:" not in db_url:
        # Handle sqlite+aiosqlite:///./data/copilot.db
        raw_path = db_url.split("///", 1)[-1]
        if raw_path:
            Path(raw_path).parent.mkdir(parents=True, exist_ok=True)


def get_engine() -> AsyncEngine:
    global _engine, _session_factory, _cached_db_url
    db_url = getattr(settings, "DATABASE_URL", "sqlite+aiosqlite:///./data/copilot.db")
    if _engine is None or _cached_db_url != db_url:
        _prepare_sqlite_dir(db_url)
        kwargs: dict[str, Any] = {"echo": False, "pool_pre_ping": True}
        if db_url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        _engine = create_async_engine(db_url, **kwargs)
        _session_factory = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)
        _cached_db_url = db_url
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    get_engine()
    assert _session_factory is not None
    return _session_factory


async def init_db(seed_users: bool = True) -> None:
    """Create database tables if they do not exist and optionally seed default demo accounts."""
    db_url = getattr(settings, "DATABASE_URL", "sqlite+aiosqlite:///./data/copilot.db")
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    _initialized_urls.add(db_url)
    if seed_users:
        await seed_default_users()


async def ensure_db_initialized() -> None:
    db_url = getattr(settings, "DATABASE_URL", "sqlite+aiosqlite:///./data/copilot.db")
    if db_url not in _initialized_urls:
        await init_db(seed_users=True)


@asynccontextmanager
async def get_db_session() -> AsyncIterator[AsyncSession]:
    await ensure_db_initialized()
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def seed_default_users() -> None:
    """Ensure default admin and standard demo users exist in the relational database."""
    from sqlalchemy.exc import IntegrityError
    from app.auth.security import hash_password

    factory = get_session_factory()
    defaults = [
        ("admin", "admin123", "admin"),
        ("user", "user123", "user"),
    ]
    async with factory() as session:
        for username, raw_pw, role in defaults:
            existing = await session.scalar(select(UserRecord).where(UserRecord.username == username))
            if existing is not None:
                continue
            try:
                session.add(
                    UserRecord(
                        username=username,
                        password_hash=hash_password(raw_pw),
                        role=role,
                        is_active=True,
                    )
                )
                await session.commit()
            except IntegrityError:
                # Safe when backend and worker seed concurrently on fresh Postgres startup
                await session.rollback()


async def reset_db_cache() -> None:
    """Dispose current async engine and reset initialization cache (used by tests)."""
    global _engine, _session_factory, _cached_db_url
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None
    _cached_db_url = None
    _initialized_urls.clear()
