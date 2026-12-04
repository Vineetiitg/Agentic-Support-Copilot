from unittest.mock import patch

import pytest
import pytest_asyncio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from app.auth.database import EvalRunRecord, get_db_session, init_db, reset_db_cache
from app.core.config import settings
from app.core.errors import CopilotError
from app.engine.document_registry import sync_registry_to_db
from app.engine.memory import add_session_message, delete_session, get_session_history, list_user_sessions
from app.routers import auth as auth_router
from app.services.feedback_service import list_feedback, record_feedback


@pytest_asyncio.fixture
async def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_copilot.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_path.as_posix()}")
    await reset_db_cache()
    await init_db(seed_users=True)
    yield db_path
    await reset_db_cache()


def _build_auth_test_app() -> FastAPI:
    mini_app = FastAPI()

    @mini_app.exception_handler(CopilotError)
    async def _err_handler(request: Request, exc: CopilotError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    mini_app.include_router(auth_router.router)
    return mini_app


@pytest.mark.asyncio
async def test_auth_login_register_and_me(isolated_db, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    client = TestClient(_build_auth_test_app())

    # Seeded admin login
    res = client.post("/auth/login", data={"username": "admin", "password": "admin123"})
    assert res.status_code == 200
    assert res.json()["role"] == "admin"

    # Register new persistent user
    reg = client.post("/auth/register", json={"username": "vineet_test", "password": "secret123"})
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["role"] == "user"

    # Duplicate register fails with 409
    dup = client.post("/auth/register", json={"username": "vineet_test", "password": "secret123"})
    assert dup.status_code == 409

    # Login with newly registered user
    login_new = client.post("/auth/login", data={"username": "vineet_test", "password": "secret123"})
    assert login_new.status_code == 200

    # /auth/me resolves user context from JWT
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user_id"] == "vineet_test"
    assert me.json()["role"] == "user"


@pytest.mark.asyncio
async def test_feedback_persistence_and_filtering(isolated_db):
    pos = await record_feedback(
        user_id="admin",
        query="Reset password?",
        answer="Click Forgot Password.",
        is_positive=True,
    )
    assert pos["is_positive"] is True
    assert pos["id"] is not None

    neg = await record_feedback(
        user_id="admin",
        query="Upload MP4?",
        answer="Yes MP4 supported.",
        is_positive=False,
        comments="Wrong format",
    )
    assert neg["is_positive"] is False

    all_items = await list_feedback(limit=10)
    assert len(all_items) == 2

    neg_only = await list_feedback(limit=10, only_negative=True)
    assert len(neg_only) == 1
    assert neg_only[0]["comments"] == "Wrong format"


@pytest.mark.asyncio
async def test_session_history_persists_without_redis(isolated_db):
    with patch("app.engine.memory.get_redis_client", side_effect=ConnectionError("Redis offline")):
        await add_session_message(
            "admin",
            "sess-db-1",
            "user",
            "How do I reset my password?",
        )
        await add_session_message(
            "admin",
            "sess-db-1",
            "assistant",
            "Click Forgot Password [doc_id: auth_guide.txt].",
            sources=[{"source": "auth_guide.txt", "snippet": "Click Forgot Password"}],
            confidence=0.96,
            cached=True,
            route="semantic_cache",
            latency_ms=42.5,
        )

        history = await get_session_history("admin", "sess-db-1", limit=10)
        assert len(history) == 2
        assert history[1]["cached"] is True
        assert history[1]["route"] == "semantic_cache"
        assert history[1]["latency_ms"] == 42.5

        sessions = await list_user_sessions("admin", limit=10)
        assert any(s["session_id"] == "sess-db-1" for s in sessions)

        deleted = await delete_session("admin", "sess-db-1")
        assert deleted is True
        assert await get_session_history("admin", "sess-db-1", limit=10) == []


@pytest.mark.asyncio
async def test_document_registry_and_eval_history_persistence(isolated_db):
    from sqlalchemy import select
    from app.auth.database import DocumentRecordDB

    await sync_registry_to_db(
        {
            "doc-1": {
                "doc_id": "doc-1",
                "source": "auth_guide.txt",
                "source_path": "data/docs/auth_guide.txt",
                "content_hash": "abc123",
                "chunk_count": 4,
                "ingested_at": "2026-12-04T00:00:00+00:00",
            }
        }
    )

    async with get_db_session() as db:
        doc = await db.scalar(select(DocumentRecordDB).where(DocumentRecordDB.doc_id == "doc-1"))
        assert doc is not None
        assert doc.chunk_count == 4

        db.add(
            EvalRunRecord(
                questions_count=55,
                source_hit_rate=1.0,
                faithfulness=0.8977,
                context_recall=0.9773,
                answer_relevancy=0.8042,
                answer_correctness=0.8029,
                context_precision=0.7386,
                ood_interception_rate=1.0,
                avg_latency_ms=3823.31,
                report_path="reports/eval_report.md",
            )
        )

    async with get_db_session() as db:
        run = await db.scalar(select(EvalRunRecord))
        assert run is not None
        assert run.questions_count == 55
        assert run.faithfulness == pytest.approx(0.8977)
