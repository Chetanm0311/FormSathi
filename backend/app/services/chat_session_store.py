"""Save and reload chat sessions so a refresh (or a server restart) keeps the conversation.

The in-memory dict in app.agents.chat_assistant.conversation is still the working copy.
This module copies it to the chat_sessions table after each change and loads it back when
the process doesn't have it.

Saving is best effort: if the database write fails, the turn still succeeds from memory and
the failure is logged, because a storage hiccup shouldn't block a citizen mid-application.
"""

import uuid
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.chat_assistant import adopt_session, export_session
from app.core.logging import logger
from app.models.chat_session import ChatSession


def _uid(user_id: str) -> uuid.UUID:
    return uuid.UUID(str(user_id))


async def save(db: AsyncSession, session: dict) -> None:
    """Write the session to the database (insert or update)."""
    try:
        data = export_session(session)
        row = await db.get(ChatSession, session["session_id"])
        if row is None:
            db.add(
                ChatSession(
                    id=session["session_id"],
                    user_id=_uid(session["user_id"]),
                    stage=session["stage"],
                    data=data,
                )
            )
        else:
            row.stage = session["stage"]
            row.data = data
        await db.commit()
    except Exception as exc:
        await db.rollback()
        logger.error("Could not save chat session %s: %s", session.get("session_id"), exc)


async def load(db: AsyncSession, session_id: str, user_id: str) -> Optional[dict]:
    """The stored session, if it exists and belongs to this user. Puts it back in memory."""
    row = await db.get(ChatSession, session_id)
    if row is None or row.user_id != _uid(user_id):
        return None
    return adopt_session(row.data)


async def latest(db: AsyncSession, user_id: str) -> Optional[dict]:
    """The user's most recently active session, loaded into memory, or None."""
    row = await db.scalar(
        select(ChatSession)
        .where(ChatSession.user_id == _uid(user_id))
        .order_by(ChatSession.updated_at.desc())
        .limit(1)
    )
    return adopt_session(row.data) if row else None


async def remove(db: AsyncSession, session_id: str, user_id: str) -> None:
    """Delete a stored session (the user started over)."""
    await db.execute(
        delete(ChatSession).where(ChatSession.id == session_id, ChatSession.user_id == _uid(user_id))
    )
    await db.commit()
