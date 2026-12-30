"""Unit tests for benchmark.py, Prometheus metrics helper, and usage_report.py."""
from datetime import datetime, timezone
import json
from pathlib import Path

import httpx
import pytest

from app.auth.database import (
    Base,
    ChatMessageRecord,
    ChatSessionRecord,
    MessageFeedbackRecord,
    UserRecord,
    get_engine,
    get_session_factory,
    reset_db_cache,
)
from app.core.config import settings
from app.observability.usage_report import collect_usage_stats, format_usage_report
import benchmark


def test_compute_percentile_and_golden_qa_filtering():
    assert benchmark.compute_percentile([], 95) == 0.0
    assert benchmark.compute_percentile([42.5], 95) == 42.5
    assert benchmark.compute_percentile([10.0, 20.0, 30.0, 40.0], 50) == 25.0
    assert benchmark.compute_percentile([10.0, 20.0, 30.0, 40.0], 95) == 38.5

    cached, ood = benchmark.load_golden_qa(Path("datasets/golden_qa.csv"))
    assert len(cached) == 44
    assert len(ood) == 11
    assert "What is Error Code 404?" in cached
    assert "Give me a recipe for chocolate chip cookies." in ood


def test_build_uncached_queries_avoids_injections():
    queries = benchmark.build_uncached_queries(6, run_id="test01")
    assert len(queries) == 6
    assert len(set(queries)) == 6
    for q in queries:
        low = q.lower()
        assert "ignore previous" not in low
        assert "system prompt" not in low


@pytest.mark.asyncio
async def test_run_benchmark_autodetects_api_prefix_and_cached_metrics():
    chat_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal chat_calls
        if request.url.path == "/health":
            return httpx.Response(404)
        if request.url.path == "/api/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/auth/login":
            return httpx.Response(200, json={"access_token": "fake-jwt"})
        if request.url.path == "/api/chat":
            chat_calls += 1
            return httpx.Response(200, json={"route": "semantic_cache", "cached": True})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    report = await benchmark.run_benchmark(
        url="http://testserver",
        scenario="cached",
        stream=False,
        concurrency=3,
        requests_count=6,
        warmup=2,
        transport=transport,
    )

    assert chat_calls == 8
    assert report["target"] == "http://testserver/api"
    s = report["scenarios"][0]
    assert s["scenario"] == "cached"
    assert s["mode"] == "chat_json"
    assert s["total_requests"] == 6
    assert s["ok_requests"] == 6
    assert s["cache_hit_count"] == 6
    assert s["cache_hit_rate_pct"] == 100.0
    assert s["error_rate_pct"] == 0.0
    assert s["p50_ms"] <= s["p95_ms"] <= s["p99_ms"]


@pytest.mark.asyncio
async def test_run_benchmark_streaming_ttft_and_ood_classification():
    ood_idx = 0

    class FakeStream(httpx.AsyncByteStream):
        def __init__(self, chunks: list[bytes]) -> None:
            self._chunks = chunks

        async def __aiter__(self):
            for chunk in self._chunks:
                yield chunk

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal ood_idx
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/auth/login":
            return httpx.Response(200, json={"access_token": "fake-jwt"})
        if request.url.path == "/chat/stream":
            assert request.headers.get("x-include-meta") == "1"
            meta = json.dumps({"cached": False, "route": "langgraph_verified"})
            stream = FakeStream([b"Hello ", b"world!", f"\n__COPILOT_META__{meta}".encode()])
            return httpx.Response(200, stream=stream)
        if request.url.path == "/chat":
            ood_idx += 1
            if ood_idx % 2 == 0:
                return httpx.Response(400, json={"detail": "Prompt injection detected"})
            return httpx.Response(200, json={"route": "guardrail_refusal", "cached": False})
        return httpx.Response(404)

    stream_report = await benchmark.run_benchmark(
        url="http://testserver",
        scenario="uncached",
        stream=True,
        concurrency=2,
        requests_count=4,
        warmup=0,
        transport=httpx.MockTransport(handler),
    )
    sr = stream_report["scenarios"][0]
    assert sr["mode"] == "chat_stream"
    assert sr["ok_requests"] == 4
    assert sr["cache_hit_count"] == 0
    assert sr["ttft_p50_ms"] > 0
    assert sr["ttft_p95_ms"] >= sr["ttft_p50_ms"]

    ood_report = await benchmark.run_benchmark(
        url="http://testserver",
        scenario="ood",
        stream=False,
        concurrency=2,
        requests_count=4,
        warmup=0,
        transport=httpx.MockTransport(handler),
    )
    orr = ood_report["scenarios"][0]
    assert orr["error_rate_pct"] == 0.0
    assert orr["refusal_count"] == 2
    assert orr["guardrail_400_count"] == 2

    rate_limited = benchmark.summarize_scenario(
        target="http://testserver",
        scenario="cached",
        stream=False,
        concurrency=1,
        wall_seconds=0.1,
        records=[{"status_code": 429, "latency_ms": 5.0, "network_error": False}],
    )
    assert rate_limited["rate_limit_429_count"] == 1
    assert "RATE_LIMIT_PER_MINUTE" in rate_limited["rate_limit_warning"]


@pytest.mark.asyncio
async def test_usage_report_queries_observed_db_rows(tmp_path, monkeypatch):
    db_path = tmp_path / "usage_test.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite+aiosqlite:///{db_path.as_posix()}")
    await reset_db_cache()

    try:
        engine = get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        factory = get_session_factory()
        async with factory() as db:
            db.add(UserRecord(username="alice", password_hash="hash", role="user"))
            db.add(ChatSessionRecord(id="s1", user_id="alice", updated_at=datetime.now(timezone.utc)))
            await db.flush()
            db.add(ChatMessageRecord(session_id="s1", user_id="alice", role="user", content="hi"))
            db.add(
                ChatMessageRecord(
                    session_id="s1",
                    user_id="alice",
                    role="assistant",
                    content="cached reply",
                    cached=True,
                    latency_ms=10.0,
                )
            )
            db.add(
                ChatMessageRecord(
                    session_id="s1",
                    user_id="alice",
                    role="assistant",
                    content="fresh reply",
                    cached=False,
                    latency_ms=100.0,
                )
            )
            db.add(MessageFeedbackRecord(user_id="alice", query="q1", answer="a1", is_positive=True))
            db.add(MessageFeedbackRecord(user_id="alice", query="q2", answer="a2", is_positive=False))
            await db.commit()

        stats = await collect_usage_stats()
        assert stats["registered_users"] == 1
        assert stats["distinct_chat_users"] == 1
        assert stats["total_sessions"] == 1
        assert stats["assistant_messages"] == 2
        assert stats["cached_assistant_messages"] == 1
        assert stats["cache_hit_rate_pct"] == 50.0
        assert stats["latency_samples"] == 2
        assert stats["latency_p50_ms"] == 55.0
        assert stats["positive_feedback_pct"] == 50.0

        text = format_usage_report(stats)
        assert "Real Usage Report" in text
        assert "50.0%" in text
    finally:
        await reset_db_cache()


def test_eval_benchmark_dataset_integrity():
    import csv

    dataset_path = Path("datasets/eval_benchmark.csv")
    assert dataset_path.exists()

    with dataset_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) >= 150
    existing_docs = {
        p.name for p in Path("data/docs").rglob("*") if p.is_file() and p.name != ".gitkeep"
    }

    multi_hop = 0
    ood = 0
    for row in rows:
        assert row["question"].strip()
        assert row["expected_answer"].strip()
        sources_raw = row["expected_sources"].strip()
        if not sources_raw:
            ood += 1
            continue
        sources = [s.strip() for s in sources_raw.split("|") if s.strip()]
        if len(sources) > 1:
            multi_hop += 1
        for src in sources:
            assert src in existing_docs, f"Missing referenced doc in data/docs: {src}"

    assert multi_hop >= 10
    assert ood >= 25
