"""Unit and endpoint tests for real-user usage analytics and synthetic traffic separation."""
from datetime import datetime, timedelta, timezone
import json

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
import pytest
import pytest_asyncio

from app.auth.database import (
    ChatMessageRecord,
    ChatSessionRecord,
    MessageFeedbackRecord,
    UserRecord,
    get_db_session,
    init_db,
    reset_db_cache,
)
from app.auth.security import create_access_token
from app.core.config import settings
from app.core.errors import CopilotError
from app.observability.usage_report import _run_cli
from app.routers import admin as admin_router
from app.services.usage_service import get_usage_summary, is_synthetic_user


@pytest_asyncio.fixture
async def isolated_usage_db(tmp_path, monkeypatch):
    db_path = tmp_path / "usage_analytics.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_path.as_posix()}")
    await reset_db_cache()
    await init_db(seed_users=True)
    yield db_path
    await reset_db_cache()


def test_is_synthetic_user_classification():
    assert is_synthetic_user("admin") is True
    assert is_synthetic_user("user") is True
    assert is_synthetic_user("local-dev") is True
    assert is_synthetic_user("guest") is True
    assert is_synthetic_user("loadtest_01") is True
    assert is_synthetic_user("Bench_Runner") is True
    assert is_synthetic_user("e2e_user_abc") is True
    assert is_synthetic_user(None) is True
    assert is_synthetic_user("alice") is False
    assert is_synthetic_user("support.engineer@corp.com") is False


@pytest.mark.asyncio
async def test_get_usage_summary_empty_db(isolated_usage_db):
    summary = await get_usage_summary(days=30, exclude_synthetic=True)
    assert summary["total_users"] == 0
    assert summary["active_users_window"] == 0
    assert summary["total_sessions"] == 0
    assert summary["total_assistant_responses"] == 0
    assert summary["cached_responses"] == 0
    assert summary["cache_hit_rate_pct"] == 0.0
    assert summary["p50_latency_ms"] is None
    assert summary["p95_latency_ms"] is None
    assert summary["feedback_positive_rate_pct"] == 0.0
    assert summary["excluded_synthetic_users"] == 2


@pytest.mark.asyncio
async def test_get_usage_summary_separates_real_vs_synthetic(isolated_usage_db):
    now = datetime.now(timezone.utc)
    old_ts = now - timedelta(days=60)

    async with get_db_session() as db:
        db.add_all(
            [
                UserRecord(username="alice", password_hash="h", role="user"),
                UserRecord(username="bob", password_hash="h", role="user"),
                UserRecord(username="loadtest_01", password_hash="h", role="user"),
                UserRecord(username="bench_worker", password_hash="h", role="user"),
                ChatSessionRecord(id="s_alice", user_id="alice", created_at=now, updated_at=now),
                ChatSessionRecord(id="s_bob", user_id="bob", created_at=now, updated_at=now),
                ChatSessionRecord(id="s_demo", user_id="user", created_at=now, updated_at=now),
                ChatSessionRecord(id="s_load", user_id="loadtest_01", created_at=now, updated_at=now),
                ChatSessionRecord(id="s_old", user_id="alice", created_at=old_ts, updated_at=old_ts),
            ]
        )
        await db.flush()
        db.add_all(
            [
                ChatMessageRecord(
                    session_id="s_alice",
                    user_id="alice",
                    role="assistant",
                    content="cached",
                    cached=True,
                    route="semantic_cache",
                    latency_ms=15.0,
                    created_at=now,
                ),
                ChatMessageRecord(
                    session_id="s_alice",
                    user_id="alice",
                    role="assistant",
                    content="verified",
                    cached=False,
                    route="langgraph_verified",
                    latency_ms=100.0,
                    created_at=now,
                ),
                ChatMessageRecord(
                    session_id="s_bob",
                    user_id="bob",
                    role="assistant",
                    content="optimistic",
                    cached=False,
                    route="langgraph_optimistic",
                    latency_ms=200.0,
                    created_at=now,
                ),
                ChatMessageRecord(
                    session_id="s_bob",
                    user_id="bob",
                    role="assistant",
                    content="refused",
                    cached=False,
                    route="guardrail_refusal",
                    latency_ms=50.0,
                    created_at=now,
                ),
                ChatMessageRecord(
                    session_id="s_old",
                    user_id="alice",
                    role="assistant",
                    content="stale",
                    cached=False,
                    route="langgraph_verified",
                    latency_ms=999.0,
                    created_at=old_ts,
                ),
                ChatMessageRecord(
                    session_id="s_demo",
                    user_id="user",
                    role="assistant",
                    content="demo cached",
                    cached=True,
                    route="semantic_cache",
                    latency_ms=5.0,
                    created_at=now,
                ),
                ChatMessageRecord(
                    session_id="s_load",
                    user_id="loadtest_01",
                    role="assistant",
                    content="load uncached",
                    cached=False,
                    route="langgraph_verified",
                    latency_ms=1200.0,
                    created_at=now,
                ),
                MessageFeedbackRecord(user_id="alice", query="q1", answer="a1", is_positive=True, created_at=now),
                MessageFeedbackRecord(user_id="bob", query="q2", answer="a2", is_positive=False, created_at=now),
                MessageFeedbackRecord(
                    user_id="loadtest_01", query="q3", answer="a3", is_positive=False, created_at=now
                ),
            ]
        )

    real_only = await get_usage_summary(days=30, exclude_synthetic=True)
    assert real_only["total_users"] == 2
    assert real_only["active_users_window"] == 2
    assert real_only["total_sessions"] == 2
    assert real_only["total_assistant_responses"] == 4
    assert real_only["cached_responses"] == 1
    assert real_only["cache_hit_rate_pct"] == 25.0
    assert real_only["route_breakdown"] == {
        "semantic_cache": 1,
        "langgraph_verified": 1,
        "langgraph_optimistic": 1,
        "guardrail_refusal": 1,
        "other": 0,
    }
    assert real_only["p50_latency_ms"] == 75.0
    assert real_only["p95_latency_ms"] == 185.0
    assert real_only["cached_p50_latency_ms"] == 15.0
    assert real_only["uncached_p50_latency_ms"] == 100.0
    assert real_only["uncached_p95_latency_ms"] == 190.0
    assert real_only["feedback_total"] == 2
    assert real_only["feedback_positive"] == 1
    assert real_only["feedback_positive_rate_pct"] == 50.0
    assert real_only["excluded_synthetic_users"] == 4
    assert real_only["excluded_synthetic_sessions"] == 2
    assert real_only["excluded_synthetic_responses"] == 2

    all_traffic = await get_usage_summary(days=30, exclude_synthetic=False)
    assert all_traffic["total_assistant_responses"] == 6
    assert all_traffic["cached_responses"] == 2
    assert all_traffic["excluded_synthetic_responses"] == 0

    md_out = await _run_cli(days=30, exclude_synthetic=True, as_json=False)
    assert "exclude_synthetic" in md_out
    assert "Route Breakdown" in md_out
    json_out = json.loads(await _run_cli(days=30, exclude_synthetic=True, as_json=True))
    assert json_out["window_days"] == 30
    assert json_out["usage"]["total_assistant_responses"] == 4


def test_admin_usage_endpoint_rbac_and_day_clamping(isolated_usage_db, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ENABLED", True)
    mini_app = FastAPI()

    @mini_app.exception_handler(CopilotError)
    async def _err_handler(request: Request, exc: CopilotError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    mini_app.include_router(admin_router.router)
    client = TestClient(mini_app)

    unauth = client.get("/admin/usage")
    assert unauth.status_code == 401

    user_token = create_access_token(data={"sub": "alice", "role": "user"})
    forbidden = client.get("/admin/usage", headers={"Authorization": f"Bearer {user_token}"})
    assert forbidden.status_code == 403

    admin_token = create_access_token(data={"sub": "admin", "role": "admin"})
    ok = client.get(
        "/admin/usage?days=999&exclude_synthetic=true",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["status"] == "ok"
    assert body["window_days"] == 365
    assert body["exclude_synthetic"] is True
    assert "route_breakdown" in body["usage"]
