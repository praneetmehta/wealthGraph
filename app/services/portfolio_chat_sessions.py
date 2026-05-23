"""In-memory portfolio chat sessions."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

ChatRole = Literal["system", "user", "assistant"]


@dataclass
class ChatMessage:
    id: str
    role: ChatRole
    content: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class PortfolioChatSession:
    id: str
    user_id: int
    model: str
    currency: str
    context_fingerprint: str
    messages: List[ChatMessage] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


_sessions: Dict[str, PortfolioChatSession] = {}


def create_session(
    *,
    user_id: int,
    model: str,
    currency: str,
    context_fingerprint: str,
) -> PortfolioChatSession:
    session = PortfolioChatSession(
        id=str(uuid.uuid4()),
        user_id=user_id,
        model=model,
        currency=currency,
        context_fingerprint=context_fingerprint,
    )
    _sessions[session.id] = session
    return session


def get_session(session_id: str, user_id: int) -> Optional[PortfolioChatSession]:
    session = _sessions.get(session_id)
    if not session or session.user_id != user_id:
        return None
    return session


def append_message(session: PortfolioChatSession, role: ChatRole, content: str) -> ChatMessage:
    message = ChatMessage(id=str(uuid.uuid4()), role=role, content=content)
    session.messages.append(message)
    session.updated_at = datetime.now(timezone.utc)
    return message


def clear_user_sessions(user_id: int) -> None:
    to_remove = [sid for sid, sess in _sessions.items() if sess.user_id == user_id]
    for sid in to_remove:
        _sessions.pop(sid, None)
