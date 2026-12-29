"""End-to-end integration tests against live Postgres, Redis, and Qdrant services."""
import uuid
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport
from sqlalchemy import delete, select

from app.auth.database import (
    ChatMessageRecord,
    ChatSessionRecord,
    UserRecord,
    get_db_session,
    init_db,
)
from app.core.config import settings
from app.core.dependencies import check_qdrant, get_qdrant_client
from app.core.errors import CopilotError
from app.core.queue import get_redis_client
from app.engine import document_registry, ingestion, retriever
from app.engine.indexer import invalidate_vector_store_cache
from app.engine.semantic_cache import (
    _cache_key,
    batch_set_cached_answers,
    get_cached_answer,
    verify_cache_match,
)
from app.guardrails.input import async_enforce_rate_limit
from app.main import app
from app.services.chat_service import save_exchange

pytestmark = [pytest.mark.e2e, pytest.mark.asyncio]


async def test_postgres_auth_rbac_and_session_persistence(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    await init_db(seed_users=True)

    username = f"e2e_user_{uuid.uuid4().hex[:8]}"
    password = "e2e-password-123"
    session_id = f"e2e-sess-{uuid.uuid4().hex[:8]}"

    try:
        async with httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
            unauth_docs = await client.get("/documents")
            assert unauth_docs.status_code == 401

            unauth_sessions = await client.get("/api/v1/sessions")
            assert unauth_sessions.status_code == 401

            reg = await client.post("/auth/register", json={"username": username, "password": password})
            assert reg.status_code == 201
            reg_body = reg.json()
            assert reg_body["role"] == "user"
            assert reg_body["access_token"]

            dup = await client.post("/auth/register", json={"username": username, "password": password})
            assert dup.status_code == 409

            login = await client.post("/auth/login", data={"username": username, "password": password})
            assert login.status_code == 200
            token = login.json()["access_token"]
            user_headers = {"Authorization": f"Bearer {token}"}

            me = await client.get("/auth/me", headers=user_headers)
            assert me.status_code == 200
            assert me.json()["user_id"] == username
            assert me.json()["role"] == "user"

            forbidden_admin_sessions = await client.get("/api/v1/admin/sessions", headers=user_headers)
            assert forbidden_admin_sessions.status_code == 403

            forbidden_ingest = await client.post(
                "/admin/ingest",
                json={"data_dir": "data/docs", "force": False},
                headers=user_headers,
            )
            assert forbidden_ingest.status_code == 403

            query_text = f"How do I reset password e2e {session_id}?"
            answer_text = "Open Settings > Security > Reset Password."
            await save_exchange(
                user_id=username,
                session_id=session_id,
                query=query_text,
                answer=answer_text,
                sources=[{"doc_id": "e2e-doc", "source": "auth_guide.txt", "snippet": answer_text}],
                confidence=0.95,
                cached=False,
                route="e2e_test",
                latency_ms=10.5,
            )

            async with get_db_session() as db:
                db_session = await db.scalar(
                    select(ChatSessionRecord).where(
                        ChatSessionRecord.id == session_id,
                        ChatSessionRecord.user_id == username,
                    )
                )
                assert db_session is not None
                db_messages = (
                    await db.scalars(
                        select(ChatMessageRecord)
                        .where(ChatMessageRecord.session_id == session_id)
                        .order_by(ChatMessageRecord.id.asc())
                    )
                ).all()
                assert len(db_messages) == 2
                assert db_messages[0].role == "user"
                assert db_messages[0].content == query_text
                assert db_messages[1].role == "assistant"
                assert db_messages[1].content == answer_text

            messages_resp = await client.get(f"/api/v1/sessions/{session_id}/messages", headers=user_headers)
            assert messages_resp.status_code == 200
            messages = messages_resp.json()["messages"]
            assert [m["content"] for m in messages] == [query_text, answer_text]
    finally:
        async with get_db_session() as db:
            await db.execute(delete(ChatMessageRecord).where(ChatMessageRecord.session_id == session_id))
            await db.execute(delete(ChatSessionRecord).where(ChatSessionRecord.id == session_id))
            await db.execute(delete(UserRecord).where(UserRecord.username == username))
        try:
            redis = await get_redis_client()
            await redis.delete(
                f"session:{username}:{session_id}:messages",
                f"session:{username}:{session_id}:meta",
                f"session:{username}:{session_id}:summary",
            )
            await redis.zrem(f"user_sessions:{username}", session_id)
            await redis.zrem("all_sessions", f"{username}:{session_id}")
        except Exception:
            pass


async def test_redis_semantic_cache_and_rate_limiter(monkeypatch):
    monkeypatch.setattr(settings, "CACHE_VERIFIER_MODE", "lightweight")
    monkeypatch.setattr(settings, "CACHE_CROSS_ENCODER_ENABLED", True)

    suffix = uuid.uuid4().hex[:8]
    q_err_404 = f"What is Error Code 404 in service {suffix}?"
    q_err_500 = f"What is Error Code 500 in service {suffix}?"
    q_pwd = f"How do I reset my account password {suffix}?"
    q_pwd_paraphrase = f"Please how do I reset my account password {suffix}?"
    q_formats = f"What file formats are supported for upload {suffix}?"
    q_mp4 = f"Can I upload MP4 videos {suffix}?"

    entries = [
        {
            "query": q_err_404,
            "answer": "Error 404 means resource not found.",
            "sources": [{"doc_id": "errors", "source": "errors.md", "snippet": "404"}],
            "confidence": 0.99,
        },
        {
            "query": q_pwd,
            "answer": "Go to Settings > Security > Reset Password.",
            "sources": [{"doc_id": "auth", "source": "auth.md", "snippet": "Reset"}],
            "confidence": 0.99,
        },
        {
            "query": q_formats,
            "answer": "Supported formats are PDF, DOCX, TXT, HTML, and Markdown.",
            "sources": [{"doc_id": "formats", "source": "formats.md", "snippet": "PDF"}],
            "confidence": 0.99,
        },
    ]

    cache_keys = [_cache_key(e["query"]) for e in entries]
    rate_client = f"e2e-rate-{suffix}"
    rate_key = f"rate_limit:{rate_client}"

    try:
        redis = await get_redis_client()
        await redis.delete(*cache_keys, rate_key)

        seeded = await batch_set_cached_answers(entries, ttl_seconds=120)
        assert seeded == 3

        hit = await get_cached_answer(q_pwd_paraphrase, similarity_threshold=0.80)
        assert hit is not None
        assert hit["cached"] is True
        assert hit["answer"] == "Go to Settings > Security > Reset Password."

        bleed_num = await get_cached_answer(q_err_500, similarity_threshold=0.70)
        assert bleed_num is None
        num_ok, num_score = await verify_cache_match(q_err_500, q_err_404, threshold=0.75)
        assert num_ok is False and num_score < 0.75

        bleed_fmt = await get_cached_answer(q_mp4, similarity_threshold=0.70)
        assert bleed_fmt is None
        fmt_ok, fmt_score = await verify_cache_match(q_mp4, q_formats, threshold=0.75)
        assert fmt_ok is False and fmt_score < 0.75

        monkeypatch.setattr(settings, "RATE_LIMIT_PER_MINUTE", 2)
        await async_enforce_rate_limit(rate_client)
        await async_enforce_rate_limit(rate_client)
        with pytest.raises(CopilotError) as exc_info:
            await async_enforce_rate_limit(rate_client)
        assert exc_info.value.status_code == 429
        assert await redis.get(rate_key) == "3"
    finally:
        try:
            redis = await get_redis_client()
            await redis.delete(*cache_keys, rate_key)
        except Exception:
            pass


async def test_qdrant_http_ingest_health_and_hybrid_retrieval(tmp_path, monkeypatch):
    docs_dir = tmp_path / "e2e_docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / "password_reset.md").write_text(
        "# Password Reset Guide\n\nTo reset your account password, navigate to Settings > Security > Reset Password.",
        encoding="utf-8",
    )
    (docs_dir / "authentication.md").write_text(
        "# Authentication\n\nAuthenticate API requests using Bearer JWT tokens in the Authorization header.",
        encoding="utf-8",
    )

    registry_file = tmp_path / "document_registry.json"
    e2e_collection = f"support_docs_e2e_{uuid.uuid4().hex[:8]}"

    monkeypatch.setattr(settings, "COLLECTION_NAME", e2e_collection)
    monkeypatch.setattr(ingestion, "load_registry", lambda: document_registry.load_registry(registry_file))
    monkeypatch.setattr(ingestion, "save_registry", lambda reg: document_registry.save_registry(reg, registry_file))
    monkeypatch.setattr(retriever, "load_registry", lambda: document_registry.load_registry(registry_file))
    monkeypatch.setattr(retriever, "query_variants", AsyncMock(return_value=[]))

    try:
        ingestion.ingest_documents(str(docs_dir), force=True)

        qdrant_status = await check_qdrant()
        assert qdrant_status["ok"] is True
        assert e2e_collection in qdrant_status["available_collections"]

        results = await retriever.retrieve_documents("How do I reset my account password?")
        assert len(results) > 0
        assert all("doc_id" in doc.metadata for doc in results)
        assert any("Reset Password" in doc.page_content for doc in results)
    finally:
        invalidate_vector_store_cache()
        try:
            client = get_qdrant_client()
            if any(c.name == e2e_collection for c in client.get_collections().collections):
                client.delete_collection(e2e_collection)
        except Exception:
            pass
