"""Read-only usage statistics report queried directly from PostgreSQL/SQLite."""
import argparse
import asyncio
import json
from typing import Any

from sqlalchemy import func, select

from app.auth.database import (
    Base,
    ChatMessageRecord,
    ChatSessionRecord,
    EvalRunRecord,
    MessageFeedbackRecord,
    UserRecord,
    ensure_db_initialized,
    get_engine,
    get_session_factory,
)
from app.services.usage_service import compute_percentile, get_usage_summary


async def collect_usage_stats() -> dict[str, Any]:
    """Collect raw database counts across all users (kept for compatibility)."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = get_session_factory()
    async with factory() as db:
        registered_users = int((await db.scalar(select(func.count(UserRecord.id)))) or 0)
        distinct_chat_users = int(
            (await db.scalar(select(func.count(func.distinct(ChatSessionRecord.user_id))))) or 0
        )
        total_sessions = int((await db.scalar(select(func.count(ChatSessionRecord.id)))) or 0)
        assistant_total = int(
            (
                await db.scalar(
                    select(func.count(ChatMessageRecord.id)).where(ChatMessageRecord.role == "assistant")
                )
            )
            or 0
        )
        assistant_cached = int(
            (
                await db.scalar(
                    select(func.count(ChatMessageRecord.id)).where(
                        ChatMessageRecord.role == "assistant",
                        ChatMessageRecord.cached.is_(True),
                    )
                )
            )
            or 0
        )
        latencies_raw = (
            await db.scalars(
                select(ChatMessageRecord.latency_ms).where(
                    ChatMessageRecord.role == "assistant",
                    ChatMessageRecord.latency_ms.is_not(None),
                )
            )
        ).all()
        latencies = [float(val) for val in latencies_raw if val is not None]
        feedback_total = int((await db.scalar(select(func.count(MessageFeedbackRecord.id)))) or 0)
        feedback_positive = int(
            (
                await db.scalar(
                    select(func.count(MessageFeedbackRecord.id)).where(
                        MessageFeedbackRecord.is_positive.is_(True)
                    )
                )
            )
            or 0
        )
        eval_runs = int((await db.scalar(select(func.count(EvalRunRecord.id)))) or 0)

    cache_hit_pct = round((assistant_cached / assistant_total) * 100.0, 2) if assistant_total else 0.0
    positive_feedback_pct = (
        round((feedback_positive / feedback_total) * 100.0, 2) if feedback_total else 0.0
    )

    return {
        "registered_users": registered_users,
        "distinct_chat_users": distinct_chat_users,
        "total_sessions": total_sessions,
        "assistant_messages": assistant_total,
        "cached_assistant_messages": assistant_cached,
        "cache_hit_rate_pct": cache_hit_pct,
        "latency_samples": len(latencies),
        "latency_p50_ms": compute_percentile(latencies, 50.0) or 0.0,
        "latency_p95_ms": compute_percentile(latencies, 95.0) or 0.0,
        "feedback_total": feedback_total,
        "feedback_positive": feedback_positive,
        "positive_feedback_pct": positive_feedback_pct,
        "eval_runs": eval_runs,
    }


def _fmt_ms(val: float | None) -> str:
    return f"{val} ms" if val is not None else "n/a"


def format_usage_summary_markdown(summary: dict[str, Any], days: int, exclude_synthetic: bool) -> str:
    rb = summary["route_breakdown"]
    lines = [
        f"# Support Docs Copilot Usage Report ({days}d window)",
        "",
        f"- **exclude_synthetic:** `{exclude_synthetic}` "
        f"(excluded: {summary['excluded_synthetic_users']} demo/synthetic users, "
        f"{summary['excluded_synthetic_sessions']} sessions, "
        f"{summary['excluded_synthetic_responses']} responses)",
        f"- **Users:** {summary['active_users_window']} active in window / {summary['total_users']} registered",
        f"- **Sessions:** {summary['total_sessions']}",
        f"- **Responses Served:** {summary['total_assistant_responses']} "
        f"({summary['cached_responses']} cached, {summary['cache_hit_rate_pct']}% cache hit rate)",
        f"- **Latency (all, n={summary['latency_sample_count']}):** "
        f"p50={_fmt_ms(summary['p50_latency_ms'])}, p95={_fmt_ms(summary['p95_latency_ms'])}",
        f"- **Latency (cached vs uncached):** "
        f"cached p50/p95={_fmt_ms(summary['cached_p50_latency_ms'])} / {_fmt_ms(summary['cached_p95_latency_ms'])} | "
        f"uncached p50/p95={_fmt_ms(summary['uncached_p50_latency_ms'])} / {_fmt_ms(summary['uncached_p95_latency_ms'])}",
        f"- **Feedback:** {summary['feedback_positive']}/{summary['feedback_total']} positive "
        f"({summary['feedback_positive_rate_pct']}%)",
        (
            "- **Route Breakdown:** "
            f"semantic_cache={rb['semantic_cache']}, "
            f"langgraph_verified={rb['langgraph_verified']}, "
            f"langgraph_optimistic={rb['langgraph_optimistic']}, "
            f"guardrail_refusal={rb['guardrail_refusal']}, "
            f"other={rb['other']}"
        ),
    ]
    return "\n".join(lines)


def format_usage_report(stats: dict[str, Any]) -> str:
    """Format raw stats dict (kept for compatibility with benchmark.py tests)."""
    lines = [
        "=== Real Usage Report (Database) ===",
        f"Registered users        : {stats['registered_users']}",
        f"Distinct active users   : {stats['distinct_chat_users']}",
        f"Total chat sessions     : {stats['total_sessions']}",
        f"Assistant messages      : {stats['assistant_messages']}",
        f"Cache hits              : {stats['cached_assistant_messages']} ({stats['cache_hit_rate_pct']}%)",
        (
            f"Latency (n={stats['latency_samples']})        : "
            f"p50={stats['latency_p50_ms']} ms | p95={stats['latency_p95_ms']} ms"
        ),
        f"Feedback positive       : {stats['feedback_positive']}/{stats['feedback_total']} "
        f"({stats['positive_feedback_pct']}%)",
        f"Evaluation runs         : {stats['eval_runs']}",
    ]
    return "\n".join(lines)


async def _run_cli(days: int, exclude_synthetic: bool, as_json: bool) -> str:
    await ensure_db_initialized()
    summary = await get_usage_summary(days=days, exclude_synthetic=exclude_synthetic)
    payload = {
        "window_days": max(1, min(365, days)),
        "exclude_synthetic": exclude_synthetic,
        "usage": summary,
    }
    if as_json:
        return json.dumps(payload, indent=2)
    return format_usage_summary_markdown(summary, payload["window_days"], exclude_synthetic)


def main() -> None:
    parser = argparse.ArgumentParser(description="Print observed usage stats from PostgreSQL/SQLite.")
    parser.add_argument("--days", type=int, default=30, help="Trailing lookback window in days (1..365).")
    parser.add_argument(
        "--include-synthetic",
        action="store_true",
        help="Include demo/load-test accounts instead of separating real traffic.",
    )
    parser.add_argument("--json", action="store_true", help="Print JSON payload instead of Markdown.")
    args = parser.parse_args()

    output = asyncio.run(
        _run_cli(
            days=args.days,
            exclude_synthetic=not args.include_synthetic,
            as_json=args.json,
        )
    )
    print(output)


if __name__ == "__main__":
    main()
