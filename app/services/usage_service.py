"""Real user usage analytics with demo and synthetic load-test traffic separation."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import math
from typing import Any

from sqlalchemy import or_, select

from app.auth.database import (
    ChatMessageRecord,
    ChatSessionRecord,
    MessageFeedbackRecord,
    UserRecord,
    get_db_session,
)

SYNTHETIC_USER_PREFIXES = ("loadtest_", "bench_", "e2e_")
DEMO_USERS = frozenset({"admin", "user", "local-dev", "guest"})

TRACKED_ROUTES = (
    "semantic_cache",
    "langgraph_verified",
    "langgraph_optimistic",
    "guardrail_refusal",
)


def is_synthetic_user(user_id: str | None) -> bool:
    """Return True for demo, anonymous fallback, or load-test/E2E accounts."""
    if not user_id:
        return True
    normalized = user_id.strip().lower()
    if normalized in DEMO_USERS:
        return True
    return normalized.startswith(SYNTHETIC_USER_PREFIXES)


def compute_percentile(values: list[float], pct: float) -> float | None:
    """Compute linear-interpolated percentile in milliseconds, or None when empty."""
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    rank = (len(ordered) - 1) * (pct / 100.0)
    low = int(math.floor(rank))
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return round(ordered[low] + (ordered[high] - ordered[low]) * frac, 2)


async def get_usage_summary(days: int = 30, exclude_synthetic: bool = True) -> dict[str, Any]:
    """Query Postgres/SQLite usage analytics over the trailing window."""
    clamped_days = max(1, min(365, int(days)))
    cutoff = datetime.now(timezone.utc) - timedelta(days=clamped_days)

    async with get_db_session() as db:
        usernames = (await db.scalars(select(UserRecord.username))).all()
        session_rows = (
            await db.execute(
                select(ChatSessionRecord.id, ChatSessionRecord.user_id).where(
                    or_(ChatSessionRecord.updated_at >= cutoff, ChatSessionRecord.created_at >= cutoff)
                )
            )
        ).all()
        assistant_rows = (
            await db.execute(
                select(
                    ChatMessageRecord.user_id,
                    ChatMessageRecord.cached,
                    ChatMessageRecord.route,
                    ChatMessageRecord.latency_ms,
                ).where(
                    ChatMessageRecord.created_at >= cutoff,
                    ChatMessageRecord.role == "assistant",
                )
            )
        ).all()
        feedback_rows = (
            await db.execute(
                select(MessageFeedbackRecord.user_id, MessageFeedbackRecord.is_positive).where(
                    MessageFeedbackRecord.created_at >= cutoff
                )
            )
        ).all()

    excluded_users = sum(1 for u in usernames if is_synthetic_user(u))
    total_users = (len(usernames) - excluded_users) if exclude_synthetic else len(usernames)

    included_sessions = [
        (sid, uid)
        for sid, uid in session_rows
        if not (exclude_synthetic and is_synthetic_user(uid))
    ]
    excluded_sessions = len(session_rows) - len(included_sessions)
    total_sessions = len(included_sessions)

    included_msgs = [
        row
        for row in assistant_rows
        if not (exclude_synthetic and is_synthetic_user(row.user_id))
    ]
    excluded_responses = len(assistant_rows) - len(included_msgs)
    total_assistant_responses = len(included_msgs)

    active_user_ids = {uid for _, uid in included_sessions if uid} | {
        row.user_id for row in included_msgs if row.user_id
    }
    active_users_window = len(active_user_ids)

    cached_responses = sum(1 for row in included_msgs if bool(row.cached))
    cache_hit_rate_pct = (
        round((cached_responses / total_assistant_responses) * 100.0, 2)
        if total_assistant_responses
        else 0.0
    )

    route_breakdown = {route: 0 for route in TRACKED_ROUTES}
    route_breakdown["other"] = 0
    for row in included_msgs:
        route_key = row.route if row.route in TRACKED_ROUTES else "other"
        route_breakdown[route_key] += 1

    all_latencies = [float(row.latency_ms) for row in included_msgs if row.latency_ms is not None]
    cached_latencies = [
        float(row.latency_ms) for row in included_msgs if row.latency_ms is not None and row.cached
    ]
    uncached_latencies = [
        float(row.latency_ms) for row in included_msgs if row.latency_ms is not None and not row.cached
    ]

    included_feedback = [
        row
        for row in feedback_rows
        if not (exclude_synthetic and is_synthetic_user(row.user_id))
    ]
    feedback_total = len(included_feedback)
    feedback_positive = sum(1 for row in included_feedback if bool(row.is_positive))
    feedback_positive_rate_pct = (
        round((feedback_positive / feedback_total) * 100.0, 2) if feedback_total else 0.0
    )

    return {
        "total_users": total_users,
        "active_users_window": active_users_window,
        "total_sessions": total_sessions,
        "total_assistant_responses": total_assistant_responses,
        "cached_responses": cached_responses,
        "cache_hit_rate_pct": cache_hit_rate_pct,
        "route_breakdown": route_breakdown,
        "latency_sample_count": len(all_latencies),
        "p50_latency_ms": compute_percentile(all_latencies, 50.0),
        "p95_latency_ms": compute_percentile(all_latencies, 95.0),
        "cached_p50_latency_ms": compute_percentile(cached_latencies, 50.0),
        "cached_p95_latency_ms": compute_percentile(cached_latencies, 95.0),
        "uncached_p50_latency_ms": compute_percentile(uncached_latencies, 50.0),
        "uncached_p95_latency_ms": compute_percentile(uncached_latencies, 95.0),
        "feedback_total": feedback_total,
        "feedback_positive": feedback_positive,
        "feedback_positive_rate_pct": feedback_positive_rate_pct,
        "excluded_synthetic_users": excluded_users if exclude_synthetic else 0,
        "excluded_synthetic_sessions": excluded_sessions if exclude_synthetic else 0,
        "excluded_synthetic_responses": excluded_responses if exclude_synthetic else 0,
    }
