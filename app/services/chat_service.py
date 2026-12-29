import asyncio
import uuid
from app.engine.memory import add_session_message, get_session_history, get_session_summary
from app.engine.query_transform import condense_query, needs_condensation, normalize_query
from app.engine.semantic_cache import get_cached_answer, set_cached_answer
from app.guardrails.output import redact_sensitive_data

async def resolve_query_speculative(query: str, chat_history: list, summary: str):
    """Condense multi-turn follow-ups only when needed without redundant retrieval."""
    if needs_condensation(query, chat_history):
        standalone_query = await condense_query(query, chat_history, summary=summary)
    else:
        standalone_query = normalize_query(query)
    return standalone_query, []

async def prepare_chat_context(user_id: str, session_id: str | None, query: str, chat_history: list):
    """Prepare session, history, and condensed standalone query concurrently."""
    from app.engine.user_memory import extract_and_save_user_facts, retrieve_user_profile

    sid = session_id or str(uuid.uuid4())
    if not chat_history:
        chat_history, summary, user_profile = await asyncio.gather(
            get_session_history(user_id, sid, limit=6),
            get_session_summary(user_id, sid),
            retrieve_user_profile(user_id, query),
        )
        chat_history = [
            {**msg, "content": redact_sensitive_data(msg["content"])}
            if isinstance(msg, dict) and isinstance(msg.get("content"), str)
            else msg
            for msg in chat_history
        ]
    else:
        summary, user_profile = await asyncio.gather(
            get_session_summary(user_id, sid),
            retrieve_user_profile(user_id, query),
        )

    if summary:
        summary = redact_sensitive_data(summary)
    if user_profile:
        user_profile = redact_sensitive_data(user_profile)
        summary = (summary + "\n" + user_profile).strip() if summary else user_profile

    asyncio.create_task(extract_and_save_user_facts(user_id, query))

    standalone_query, speculative_docs = await resolve_query_speculative(query, chat_history, summary)
    return sid, chat_history, summary, standalone_query, speculative_docs

async def check_cache(query: str):
    """Check semantic cache for a matching answer."""
    return await get_cached_answer(query)

async def save_exchange(
    user_id: str,
    session_id: str,
    query: str,
    answer: str,
    sources: list,
    confidence: float,
    cached: bool = False,
    route: str | None = None,
    latency_ms: float | None = None,
):
    """Persist both sides of the conversation and cache uncached answers."""
    if sources and not cached:
        await set_cached_answer(query, answer, sources, confidence)
    await add_session_message(user_id, session_id, "user", query)
    await add_session_message(
        user_id,
        session_id,
        "assistant",
        answer,
        sources,
        confidence,
        cached=cached,
        route=route,
        latency_ms=latency_ms,
    )
