from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import desc, select

from app.auth.database import MessageFeedbackRecord, get_db_session
from app.core.logging import logger


async def record_feedback(
    user_id: str,
    query: str,
    answer: str,
    is_positive: bool,
    comments: Optional[str] = None,
    session_id: Optional[str] = None,
) -> dict[str, Any]:
    """Persist user thumbs-up/down feedback into the relational database."""
    try:
        async with get_db_session() as session:
            entry = MessageFeedbackRecord(
                user_id=user_id,
                session_id=session_id,
                query=query,
                answer=answer,
                is_positive=is_positive,
                comments=comments,
            )
            session.add(entry)
            await session.flush()
            return {
                "id": entry.id,
                "user_id": entry.user_id,
                "is_positive": entry.is_positive,
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
            }
    except Exception as exc:
        logger.warning(f"Failed to persist feedback to DB ({exc})")
        return {"id": None, "user_id": user_id, "is_positive": is_positive}


async def list_feedback(limit: int = 50, only_negative: bool = False) -> list[dict[str, Any]]:
    """Return recent feedback entries for administrative review."""
    try:
        async with get_db_session() as session:
            stmt = select(MessageFeedbackRecord).order_by(desc(MessageFeedbackRecord.created_at)).limit(limit)
            if only_negative:
                stmt = stmt.where(MessageFeedbackRecord.is_positive.is_(False))
            rows = (await session.scalars(stmt)).all()
            return [
                {
                    "id": row.id,
                    "user_id": row.user_id,
                    "session_id": row.session_id,
                    "query": row.query,
                    "answer": row.answer,
                    "is_positive": row.is_positive,
                    "comments": row.comments,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in rows
            ]
    except Exception as exc:
        logger.warning(f"Failed to fetch feedback list from DB ({exc})")
        return []
