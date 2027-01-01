from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from threading import RLock
from time import monotonic
from typing import Literal


@dataclass(frozen=True)
class ConversationTurn:
    role: Literal["user", "assistant"]
    content: str


@dataclass
class _Session:
    turns: deque[ConversationTurn]
    updated_at: float = field(default_factory=monotonic)


class ConversationService:
    """Thread-safe, in-memory conversation history isolated by call ID."""

    def __init__(self, max_turns: int = 8, ttl_seconds: int = 3600):
        if max_turns < 1 or ttl_seconds < 1:
            raise ValueError("max_turns and ttl_seconds must be positive")
        self.max_turns = max_turns
        self.ttl_seconds = ttl_seconds
        self._sessions: dict[str, _Session] = {}
        self._lock = RLock()

    def start_session(self, call_id: str) -> None:
        self._validate_call_id(call_id)
        with self._lock:
            self._sessions[call_id] = _Session(deque(maxlen=self.max_turns * 2))

    def get_history(self, call_id: str) -> list[dict[str, str]]:
        self._validate_call_id(call_id)
        with self._lock:
            self._expire_locked()
            session = self._sessions.get(call_id)
            if session is None:
                return []
            session.updated_at = monotonic()
            return [{"role": t.role, "content": t.content} for t in session.turns]

    def add_turn(self, call_id: str, user_text: str, assistant_text: str) -> bool:
        self._validate_call_id(call_id)
        user_text, assistant_text = user_text.strip(), assistant_text.strip()
        if not user_text or not assistant_text:
            return False
        with self._lock:
            self._expire_locked()
            session = self._sessions.get(call_id)
            if session is None:
                return False
            session.turns.extend((ConversationTurn("user", user_text),
                                  ConversationTurn("assistant", assistant_text)))
            session.updated_at = monotonic()
            return True

    def clear_session(self, call_id: str) -> None:
        self._validate_call_id(call_id)
        with self._lock:
            self._sessions.pop(call_id, None)

    def _expire_locked(self) -> None:
        now = monotonic()
        for call_id in [key for key, value in self._sessions.items()
                        if now - value.updated_at > self.ttl_seconds]:
            self._sessions.pop(call_id, None)

    @staticmethod
    def _validate_call_id(call_id: str) -> None:
        if not isinstance(call_id, str) or not call_id.strip():
            raise ValueError("call_id must be a non-empty string")
